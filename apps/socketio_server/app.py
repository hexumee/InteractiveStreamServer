import asyncio
import glob
import json
import os
import random
import socketio
import time
import uvicorn

from core.types import ActivityVariantType, StatusType
from core.providers import DEPENDENCY_PROVIDER


sio = socketio.AsyncServer(async_mode='asgi', async_handlers=True, cors_allowed_origins="*", ping_interval=30, ping_timeout=120, max_http_buffer_size=100_000_000)
app = socketio.ASGIApp(sio)

database = DEPENDENCY_PROVIDER.provide_database()
obs = DEPENDENCY_PROVIDER.provide_obs()
repository = DEPENDENCY_PROVIDER.provide_repository()


@sio.on("connect")
async def handle_connect(sid, environ):
    client_identity = dict(environ["asgi.scope"]["headers"]).get(b"identity", b"").decode()
    print(f"Client {sid} connected – identity: {client_identity}")

    if client_identity == "unity":
        dummies = await database.get_dummies()
        for dummy in dummies:
            await sio.emit("put_dummy", {"character_id": dummy.id, "from": dummy.user, "preference": dummy.preference})


@sio.on("disconnect")
async def handle_disconnect(sid):
    print(f"Client {sid} disconnected")


@sio.on("get_pinned_activities")
async def get_pinned_activities(_):
    pinned_activities = glob.glob(f"TOPIC/*", root_dir=f"pinned{os.environ['OVERLAY_MODE']}") + \
                        glob.glob(f"CHAT/*", root_dir=f"pinned{os.environ['OVERLAY_MODE']}") # + \
                        # glob.glob(f"STANDUP/*", root_dir=f"pinned{os.environ['OVERLAY_MODE']}") + \
                        # glob.glob(f"MASHUP/*", root_dir=f"pinned{os.environ['OVERLAY_MODE']}")

    random.shuffle(pinned_activities)

    for type_id_pair in pinned_activities:
        activity_type, activity_id = type_id_pair.split(os.sep)

        print(f"pinned{os.environ['OVERLAY_MODE']}/{activity_type}/{activity_id}/manifest.json")
        with open(f"pinned{os.environ['OVERLAY_MODE']}/{activity_type}/{activity_id}/manifest.json", encoding="UTF-8") as payload:
            payload_manifest = json.load(payload)

            await sio.emit("activity_is_ready", {"priority": 2147483647,
                                                       "id": int(activity_id),
                                                       "payload_type": ActivityVariantType(activity_type).value,
                                                       "payload_service": "Pinned",
                                                       "from": payload_manifest["from"],
                                                       "topic": payload_manifest["topic"],
                                                       "link": payload_manifest["link"],
                                                       "region": payload_manifest["region"],
                                                       "payload": payload_manifest["payload"]})


@sio.on("queue_is_empty")
async def queue_is_empty(_):
    await sio.emit("queue_is_empty")


@sio.on("activity_is_in_progress")
async def activity_is_in_progress(_, data):
    await sio.emit("activity_is_in_progress", data)


@sio.on("activity_is_ready")
async def activity_is_ready(_, data):
    await sio.emit("activity_is_ready", data)


@sio.on("activity_is_presenting")
async def activity_is_presenting(_, data):
    await database.update_activity_status(data["id"], status=StatusType.PRESENTING)


@sio.on("start_recording_activity")
async def start_recording_activity(_):
    try:
        await asyncio.to_thread(obs.start_recording)
    except Exception:
        print("Unable to start recording as OBS backend is not available.")


@sio.on("stop_recording_activity")
async def stop_recording_activity(_, data):
    try:
        await asyncio.to_thread(obs.stop_recording)
        results = await asyncio.to_thread(obs.wait_for_results)

        mkv_path = repository.expand("OBS Recordings", f"{data['id']} _ {data['type']} _ {int(time.time())}.mkv")
        json_path = repository.provide(f"output/{data['source']}/{data['type']}/{data['id']}/manifest.json")

        os.rename(results.datain["outputPath"], mkv_path)

        await sio.emit("add_to_uploader_queue", {"video_path": os.path.abspath(mkv_path), "manifest_path": os.path.abspath(json_path)})
    except Exception:
        print("Unable to stop recording as OBS backend is not available.")


@sio.on("activity_is_done")
async def activity_is_done(_, data):
    await database.update_activity_status(data["id"], status=StatusType.DONE)


@sio.on("skip_current_scene")
async def skip_current_scene(_):
    await sio.emit("skip_current_scene")


@sio.on("skip_future_scene")
async def skip_future_scene(_, data):
    await sio.emit("skip_future_scene", data)


@sio.on("bot_is_delaying_tasks")
async def bot_is_delaying_tasks(_):
    await sio.emit("bot_is_delaying_tasks")


@sio.on("bot_is_accepting_tasks")
async def bot_is_accepting_tasks(_):
    await database.restore_delayed_tasks()
    await sio.emit("bot_is_accepting_tasks")


@sio.on("send_ping_message")
async def send_ping_message(_, data):
    await sio.emit("send_ping_message", data)


@sio.on("delete_ping_message")
async def delete_ping_message(_):
    await sio.emit("delete_ping_message")


@sio.on("log_scenario")
async def log_scenario(_, data):
    await sio.emit("log_scenario", data)


@sio.on("log_mashup")
async def log_mashup(_, data):
    await sio.emit("log_mashup", data)


@sio.on("log_donation")
async def log_donation(_, data):
    await sio.emit("log_donation", data)


@sio.on("show_overlay_message")
async def show_overlay_message(_, data):
    await sio.emit("show_overlay_message", data)


@sio.on("put_dummy")
async def put_dummy(_, data):
    await sio.emit("put_dummy", data)


@sio.on("remove_dummy_by_id")
async def remove_dummy_by_id(_, data):
    await sio.emit("remove_dummy_by_id", data)


async def main():
    await database.connect()

    config = uvicorn.Config(app, host="0.0.0.0", port=5000)
    server = uvicorn.Server(config)

    await server.serve()


if __name__ == "__main__":
    asyncio.run(main(), loop_factory=asyncio.SelectorEventLoop)
