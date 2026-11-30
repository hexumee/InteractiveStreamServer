import asyncio
import json
import os
import uvicorn
from contextlib import asynccontextmanager
from typing import Annotated
from fastapi import FastAPI, Depends
from fastapi.responses import FileResponse
from socketio import AsyncClient

from core.database import PostgresDB
from core.providers import DEPENDENCY_PROVIDER
from core.repositories import PersistentRepository, RamdiskRepository
from core.types import ActivitySourceType, ActivityVariantType, StatusType, ActivityInfo, TaskInfo
from core.workers import QueueWorker

from schemas import AddActivityRequest, PushActivityRequest


@asynccontextmanager
async def lifespan(app: FastAPI):
    repository = DEPENDENCY_PROVIDER.provide_repository()
    bert = DEPENDENCY_PROVIDER.provide_bert()
    rvc = DEPENDENCY_PROVIDER.provide_rvc()
    database = DEPENDENCY_PROVIDER.provide_database()
    sio = DEPENDENCY_PROVIDER.provide_sio()
    queue_worker = DEPENDENCY_PROVIDER.provide_queue_worker()

    await asyncio.to_thread(repository.initialize)
    await asyncio.to_thread(bert.initialize)
    await asyncio.to_thread(rvc.initialize)
    await database.connect()
    await sio.connect(os.environ["SOCKETIO_SERVER_URL"], transports="websocket", headers={"identity": "restapi_server"})
    await queue_worker.start()

    try:
        yield
    finally:
        await queue_worker.stop()
        await sio.disconnect()
        await database.disconnect()


app = FastAPI(lifespan=lifespan)


@app.get("/check_user_timeout")
async def check_user_timeout(user: str, activity_type: ActivityVariantType,
                             queue_worker: Annotated[QueueWorker, Depends(DEPENDENCY_PROVIDER.provide_queue_worker)]):
    if activity_type == ActivityVariantType.MASHUP and await queue_worker.has_timeout(user, is_task_heavy=True):
        return {"status": "HAS_COOLDOWN", "time_left": await queue_worker.get_timeout(user, is_task_heavy=True)}
    elif activity_type != ActivityVariantType.MASHUP and await queue_worker.has_timeout(user, is_task_heavy=False):
        return {"status": "HAS_COOLDOWN", "time_left": await queue_worker.get_timeout(user, is_task_heavy=False)}
    else:
        return {"status": "HAS_NO_COOLDOWN"}


@app.post("/add_activity")
async def add_activity(request: AddActivityRequest,
                       database: Annotated[PostgresDB, Depends(DEPENDENCY_PROVIDER.provide_database)],
                       client: Annotated[AsyncClient, Depends(DEPENDENCY_PROVIDER.provide_sio)],
                       queue_worker: Annotated[QueueWorker, Depends(DEPENDENCY_PROVIDER.provide_queue_worker)]):
    activity_type = request.activity_type
    activity_service = request.activity_service
    user = request.user
    text = request.text
    link = request.link
    preference = request.preference
    voice_model = request.voice_model

    task: TaskInfo = await database.add_activity(ActivityInfo(None, activity_type, activity_service, user, StatusType.PENDING, text, link, preference, voice_model, None))
    row_id, incomplete_tasks, tasks_before, waiting_time = task.id, task.incomplete_tasks, task.tasks_before, task.waiting_time

    if activity_service == ActivitySourceType.DONATEPAY:
        print(f"Пришел донат от {user} - ID {row_id} - {text if text != '' else link}")
        await client.emit("log_donation", {"row_id": row_id, "activity_type": activity_type.value, "from": user})
    else:
        print(f"Пришел {activity_type.value} от {user} из {activity_service.value} - ID {row_id} - {text}")

    if activity_type == ActivityVariantType.MASHUP:
        await client.emit("log_mashup", {"row_id": row_id, "source": activity_service.value, "link": link})
    elif activity_type == ActivityVariantType.NAMED_DUMMY:
        if preference != "":
            await client.emit("put_dummy", {"character_id": row_id, "from": user, "preference": preference})

        await database.update_activity_status(row_id, StatusType.DONE)

        return {"status": "DUMMY_SPAWNED", "character_name": user, "preference": preference}

    user_timeout = await queue_worker.add_timeout(user, activity_type, incomplete_tasks)

    if not queue_worker.is_active():
        await database.update_activity_status(row_id, StatusType.DELAYED)
        return {"status": "DELAYED", "row_id": row_id, "timeout": user_timeout}

    return {"status": "ACCEPTED", "row_id": row_id, "timeout": user_timeout, "tasks_before": tasks_before, "waiting_time": waiting_time}


@app.get("/get_queue_info")
async def get_queue_info(database: Annotated[PostgresDB, Depends(DEPENDENCY_PROVIDER.provide_database)]):
    return {
        "ready": await database.get_ready_tasks(),
        "in_progress": await database.get_running_tasks(),
        "pending": await database.get_pending_tasks(),
    }


@app.get("/stream_audio")
async def stream_audio(path: str, repository: Annotated[PersistentRepository | RamdiskRepository, Depends(DEPENDENCY_PROVIDER.provide_repository)]):
    if "pinned" in path:
        return FileResponse(path, media_type="audio/wav")

    return FileResponse(repository.provide(path), media_type="audio/wav")


@app.post("/push_ready_activity")
async def push_ready_activity(request: PushActivityRequest,
                              repository: Annotated[PersistentRepository | RamdiskRepository, Depends(DEPENDENCY_PROVIDER.provide_repository)],
                              client: Annotated[AsyncClient, Depends(DEPENDENCY_PROVIDER.provide_sio)],
                              database: Annotated[PostgresDB, Depends(DEPENDENCY_PROVIDER.provide_database)]):
    activity_id = request.activity_id
    activity_type = request.activity_type
    activity_service = request.activity_service

    payload_manifest = json.loads(repository.read(f"output/{activity_service.value}/{activity_type.value}/{activity_id}/", "manifest.json"))

    await client.emit("activity_is_ready", {"priority": activity_id,
                                                       "id": activity_id,
                                                       "payload_type": activity_type.value,
                                                       "payload_service": activity_service.value,
                                                       "from": payload_manifest["from"],
                                                       "topic": payload_manifest["topic"],
                                                       "link": payload_manifest["link"],
                                                       "region": payload_manifest["region"],
                                                       "payload": payload_manifest["payload"]})

    await database.update_activity_status(activity_id, StatusType.READY)

    return {"status": "Activity was pushed, check queue"}


@app.put("/skip_current_scene")
async def skip_current_scene(client: Annotated[AsyncClient, Depends(DEPENDENCY_PROVIDER.provide_sio)]):
    await client.emit("skip_current_scene")
    return {"status": "Requested to skip the current scene, check Unity"}


@app.put("/skip_future_scene")
async def skip_future_scene(activity_id: int,
                            client: Annotated[AsyncClient, Depends(DEPENDENCY_PROVIDER.provide_sio)],
                            database: Annotated[PostgresDB, Depends(DEPENDENCY_PROVIDER.provide_database)]):
    await client.emit("skip_future_scene", {"activity_id": activity_id})
    await database.update_activity_status(activity_id, StatusType.DECLINED)

    return {"status": f"Requested to skip the scene #{activity_id}, check Unity"}


@app.put("/toggle_bot_status")
async def toggle_bot_status(queue_worker: Annotated[QueueWorker, Depends(DEPENDENCY_PROVIDER.provide_queue_worker)],
                            client: Annotated[AsyncClient, Depends(DEPENDENCY_PROVIDER.provide_sio)]):
    if queue_worker.is_active():
        queue_worker.pause()
        await client.emit("bot_is_delaying_tasks")
    else:
        queue_worker.resume()
        await client.emit("bot_is_accepting_tasks")

    return {"status": f"Bot has changed its state"}


@app.delete("/remove_dummy")
async def remove_dummy(dummy_id: int, client: Annotated[AsyncClient, Depends(DEPENDENCY_PROVIDER.provide_sio)]):
    await client.emit("remove_dummy_by_id", {"dummy_id": dummy_id})
    return {"status": f"Requested to remove dummy with ID={dummy_id}, check Unity"}


async def main():
    config = uvicorn.Config(app, host="0.0.0.0", port=8000)
    server = uvicorn.Server(config)

    await server.serve()


if __name__ == "__main__":
    asyncio.run(main(), loop_factory=asyncio.SelectorEventLoop)
