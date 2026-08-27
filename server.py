import math
import os
import json
import random
import regex
import socketio
import threading
import time
import traceback
import uvicorn
import yt_dlp
from concurrent.futures import ThreadPoolExecutor
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from core.activities import Topic, Mashup, Standup, Chat
from core.providers import DEPENDENCY_PROVIDER
from core.types import ActivityVariantType, StatusType, ActivitySourceType, ActivityInfo, TaskInfo


APP = FastAPI()
APP.mount("/webpanel", StaticFiles(directory="./webapps/AdminPanel", html=True), name="webpanel")
APP.mount("/actman", StaticFiles(directory="./webapps/ActivityManager", html=True), name="actman")
APP.mount("/overlay", StaticFiles(directory="./webapps/MessageOverlay", html=True), name="overlay")

LOCAL_SOCKET_CLIENT = socketio.Client(engineio_logger=False, logger=False)

TPE = ThreadPoolExecutor(max_workers=1)
fails_counter = {}

is_bot_at_rest = False

timeouts = {}
lock = threading.Lock()


def add_timeout(user_id: str | int, task_type: ActivityVariantType, value: int):
    global timeouts

    task_group = "heavy" if task_type == ActivityVariantType.MASHUP else "general"

    with lock:
        timeouts.setdefault(user_id, {})
        timeouts[user_id][task_group] = time.monotonic() + value


def has_timeout(user_id: str | int, is_task_heavy: bool) -> bool:
    global timeouts

    task_group = "heavy" if is_task_heavy else "general"

    with lock:
        expires = timeouts.get(user_id, {}).get(task_group)

    return expires is not None and expires > time.monotonic()


def get_timeout(user_id: str | int, is_task_heavy: bool) -> int:
    global timeouts

    task_group = "heavy" if is_task_heavy else "general"

    with lock:
        expires = timeouts.get(user_id, {}).get(task_group)

    return max(0, math.ceil(expires - time.monotonic())) if expires is not None else 0


def timeout_worker():
    global timeouts

    while True:
        now = time.monotonic()

        with lock:
            for user_id in list(timeouts):
                user_timeouts = timeouts[user_id]

                for group in list(user_timeouts):
                    if user_timeouts[group] <= now:
                        del user_timeouts[group]

                if not user_timeouts:
                    del timeouts[user_id]

        time.sleep(1)


def handle_payload(func_args: ActivityInfo):
    row_id: int = func_args.row_id
    payload_type: ActivityVariantType = func_args.payload_type
    payload_service: ActivitySourceType = func_args.payload_service
    user: str = func_args.user
    text: str | None = func_args.text
    link: str | None = func_args.link
    preference: str | None = func_args.preference
    voice_model: str | None = func_args.voice_model

    contents = text if text is not None and text.strip() != "" else link
    print(f'\nНачата генерация {payload_type.value} из {payload_service.value} "{contents}" - ID {row_id}')
    LOCAL_SOCKET_CLIENT.emit("payload_status", {"type": payload_type.value, "from": user})

    payload_obj = None
    if payload_type == ActivityVariantType.MASHUP:
        payload_obj = Mashup(row_id, payload_service, payload_type, additional_info={"from": user, "link": link, "preferred_character": preference, "voice_model": voice_model})
        payload_obj.generate_payload()
    elif payload_type in (ActivityVariantType.TOPIC, ActivityVariantType.STANDUP, ActivityVariantType.CHAT):
        text = regex.sub(r"#search", "", text, flags=regex.IGNORECASE).strip()

        if payload_type == ActivityVariantType.TOPIC:
            payload_obj = Topic(row_id, payload_service, payload_type, additional_info={"from": user, "topic": text})
        elif payload_type == ActivityVariantType.STANDUP:
            payload_obj = Standup(row_id, payload_service, payload_type, additional_info={"from": user, "topic": text, "preferred_character": preference})
        elif payload_type == ActivityVariantType.CHAT:
            payload_obj = Chat(row_id, payload_service, payload_type, additional_info={"from": user, "topic": text})

        if not payload_obj.has_cached_response():
            if row_id not in fails_counter:
                # response = DEPENDENCY_PROVIDER.provide_scraper().get_response(payload_obj.generate_prompt(True), provider="openai")
                response = DEPENDENCY_PROVIDER.provide_scraper().get_response(payload_obj.generate_prompt(False), provider="gemini")
            elif row_id in fails_counter and fails_counter[row_id] == 1:
                #response = DEPENDENCY_PROVIDER.provide_scraper().get_response(payload_obj.generate_prompt(True), provider="openai")
                response = DEPENDENCY_PROVIDER.provide_scraper().get_response(payload_obj.generate_prompt(False), provider="gemini")
            else:
                #response = DEPENDENCY_PROVIDER.provide_llm().make_prompt_gpt(payload_obj.generate_prompt(True))
                response = DEPENDENCY_PROVIDER.provide_scraper().get_response(payload_obj.generate_prompt(False), provider="gemini")

            LOCAL_SOCKET_CLIENT.emit("notify_dialogue", {"row_id": row_id, "source": payload_service.value, "message": response.replace("\n\n", "\n")})
            payload_obj.set_cached_response(response)

        payload_obj.generate_payload()

    payload_manifest = json.loads(DEPENDENCY_PROVIDER.provide_repository().read(payload_obj.payload_path, "manifest.json"))
    LOCAL_SOCKET_CLIENT.emit("payload_done", {"priority": row_id,
                                                         "id": row_id,
                                                         "payload_type": payload_type.value,
                                                         "payload_service": payload_service.value,
                                                         "from": user,
                                                         "topic": text,
                                                         "link": link,
                                                         "region": payload_manifest["region"],
                                                         "payload": payload_manifest["payload"]})


def worker():
    global fails_counter

    while True:
        time.sleep(10)

        current_task_info = DEPENDENCY_PROVIDER.provide_database().get_next_pending_task()

        if current_task_info is None:
            continue

        try:
            future = TPE.submit(handle_payload, current_task_info)
            future.result()
        except (RuntimeError, Exception) as _:
            print(traceback.format_exc())

            DEPENDENCY_PROVIDER.provide_database().update_activity_status(current_task_info.row_id, StatusType.SKIPPED)

            if current_task_info.row_id not in fails_counter:
                fails_counter[current_task_info.row_id] = 1
            else:
                fails_counter[current_task_info.row_id] += 1

            if fails_counter[current_task_info.row_id] > 3:
                print(f"Таска #{current_task_info.row_id} упала более 3 раз.")
                del fails_counter[current_task_info.row_id]
                DEPENDENCY_PROVIDER.provide_database().update_activity_status(current_task_info.row_id, StatusType.FAILED)

def rerun_skipped():
    while True:
        time.sleep(60)
        print("Going to re-run skipped tasks!")
        DEPENDENCY_PROVIDER.provide_database().rerun_skipped_tasks()


def pgdb_restore():
    time.sleep(30)
    print("Going to restore ready and incomplete tasks!")
    DEPENDENCY_PROVIDER.provide_database().restore_before_crash_state()


@APP.get("/webpanel")
def webpanel():
    return FileResponse("./webapps/AdminPanel/index.html")


@APP.get("/overlay")
def overlay():
    return FileResponse("./webapps/MessageOverlay/index.html")


@APP.get("/actman")
def actman():
    return FileResponse("./webapps/ActivityManager/index.html")


@APP.get("/toggle_bot_sleep")
def toggle_bot_sleep():
    global is_bot_at_rest

    is_bot_at_rest = not is_bot_at_rest

    if is_bot_at_rest:
        LOCAL_SOCKET_CLIENT.emit("bot_is_sleeping")
    else:
        LOCAL_SOCKET_CLIENT.emit("bot_is_awake")

    return {"status": f"Bot is {'' if is_bot_at_rest else 'not '}sleeping."}


@APP.get("/check_timeout")
def check_timeout(user: str, payload_type: ActivityVariantType):
    if payload_type == ActivityVariantType.MASHUP and has_timeout(user, is_task_heavy=True):
        return {"status": "HAS_COOLDOWN", "time_left": get_timeout(user, is_task_heavy=True)}
    elif payload_type != ActivityVariantType.MASHUP and has_timeout(user, is_task_heavy=False):
        return {"status": "HAS_COOLDOWN", "time_left": get_timeout(user, is_task_heavy=False)}
    else:
        return {"status": "HAS_NO_COOLDOWN"}


@APP.get("/add_payload")
def add_payload(payload_type: ActivityVariantType, payload_service: ActivitySourceType, user: str, text: str | None, link: str | None, preference: str | None, voice_model: str | None):
    global is_bot_at_rest

    payload_info: ActivityInfo = ActivityInfo(-1, payload_type, payload_service, user, StatusType.PENDING, text, link, preference, voice_model, None)
    task: TaskInfo = DEPENDENCY_PROVIDER.provide_database().add_activity(payload_info)
    row_id, incomplete_tasks, tasks_before, waiting_time = task.id, task.incomplete_tasks, task.tasks_before, task.waiting_time
    payload_info.row_id = row_id

    if payload_service == ActivitySourceType.DONATEPAY:
        print(f"Пришел донат от {user} - ID {row_id} - {text if text != '' else link}")
        LOCAL_SOCKET_CLIENT.emit("notify_support", {"row_id": row_id, "pl_type": payload_type.value, "who": user})
    else:
        print(f"Пришел {payload_type.value} от {user} из {payload_service.value} - ID {row_id} - {text}")

    if payload_type == ActivityVariantType.MASHUP:
        params = yt_dlp.YoutubeDL({'noplaylist': True}).extract_info(link, download=False)
        DEPENDENCY_PROVIDER.provide_database().update_activity_video_name(row_id, params.get("title", ""))
        LOCAL_SOCKET_CLIENT.emit("notify_mashup", {"row_id": row_id, "source": payload_service.value, "link": link})

    if payload_type == ActivityVariantType.NAMED_DUMMY:
        LOCAL_SOCKET_CLIENT.emit("put_dummy", {"character_id": row_id, "from": user, "preference": preference})
        DEPENDENCY_PROVIDER.provide_database().update_activity_status(row_id, StatusType.DONE)

        return {"status": "DUMMY_SPAWNED", "character_name": user, "preference": preference}

    new_timeout = 30
    if incomplete_tasks <= 5:
        new_timeout = 30
    elif 5 < incomplete_tasks <= 7:
        new_timeout = 60
    elif 7 < incomplete_tasks <= 10:
        new_timeout = 120
    elif 10 < incomplete_tasks <= 15:
        new_timeout = 300
    elif incomplete_tasks > 15:
        new_timeout = 600

    if payload_type == ActivityVariantType.MASHUP:
        new_timeout = 600

    add_timeout(user, payload_type, new_timeout)

    if is_bot_at_rest:
        DEPENDENCY_PROVIDER.provide_database().update_activity_status(row_id, StatusType.DELAYED)
        return {"status": "DELAYED", "row_id": row_id, "timeout": new_timeout}

    return {"status": "ACCEPTED", "row_id": row_id, "timeout": new_timeout, "tasks_before": tasks_before, "waiting_time": waiting_time}


@APP.get("/restore_characters")
def restore_characters():
    threading.Thread(target=DEPENDENCY_PROVIDER.provide_database().restore_characters).start()

    return {"status": "Check scene"}


@APP.get("/reupload_info")
def reupload_info():
    LOCAL_SOCKET_CLIENT.emit("reupload_info")
    return {"status": "Check #info"}


@APP.get("/reupload_faq")
def reupload_faq():
    LOCAL_SOCKET_CLIENT.emit("reupload_faq")
    return {"status": "Check #faq"}


@APP.get("/test_embed")
def test_embed(embed: str):
    LOCAL_SOCKET_CLIENT.emit("test_embed", {"embed": embed})
    return {"status": "Check #commands"}


@APP.get("/test_overlay")
def test_overlay(message: str):
    LOCAL_SOCKET_CLIENT.emit("show_overlay_message", {"message": message, "being_repeated": False, "is_pinned": False})


@APP.get("/skip_scene")
def skip_scene():
    LOCAL_SOCKET_CLIENT.emit("skip_scene")
    return {"status": "Scene was skipped, check scene"}


@APP.get("/skip_by_id")
def skip_by_id(skippable_id: int):
    DEPENDENCY_PROVIDER.provide_database().update_activity_status(skippable_id, StatusType.DECLINED)
    LOCAL_SOCKET_CLIENT.emit("skip_by_id", {"scene_id": skippable_id})

    return {"status": "Scene was skipped, check queue"}


@APP.get("/push_ready_payload")
def push_ready_payload(payload_id: int, payload_type: ActivityVariantType, payload_service: ActivitySourceType):
    payload_manifest = json.loads(DEPENDENCY_PROVIDER.provide_repository().read(f"output/{payload_service.value}/{payload_type.value}/{payload_id}/", "manifest.json"))
    LOCAL_SOCKET_CLIENT.emit("payload_done", {"priority": payload_id,
                                                         "id": payload_id,
                                                         "payload_type": payload_type.value,
                                                         "payload_service": payload_service.value,
                                                         "from": payload_manifest["from"],
                                                         "topic": payload_manifest["topic"],
                                                         "link": payload_manifest["link"],
                                                         "region": payload_manifest["region"],
                                                         "payload": payload_manifest["payload"]})

    DEPENDENCY_PROVIDER.provide_database().update_activity_status(payload_id, StatusType.READY)

    return {"status": "Payload was emitted, check scene"}


@APP.get("/remove_character")
def remove_character(character_id: int):
    LOCAL_SOCKET_CLIENT.emit("remove_character_by_id", {"character_id": character_id})
    return {"status": "Character was deleted, check scene"}


@APP.get("/remove_asu")
def remove_asu(removable_id: int):
    DEPENDENCY_PROVIDER.provide_database().update_activity_status(removable_id, StatusType.DECLINED)

    return {"status": "Check #queue"}


@APP.get("/request_queue")
def request_queue():
    ready_layer = DEPENDENCY_PROVIDER.provide_database().get_ready_tasks()
    in_progress_layer = DEPENDENCY_PROVIDER.provide_database().get_running_tasks()
    pending_layer = DEPENDENCY_PROVIDER.provide_database().get_pending_tasks()

    embed_data = {"ready": [], "in_progress": [], "pending": []}

    for row in ready_layer:
        embed_data["ready"].append(row)

    for row in in_progress_layer:
        embed_data["in_progress"].append(row)

    for row in pending_layer:
        embed_data["pending"].append(row)

    return embed_data


@APP.get("/stream_audio")
def stream_audio(path: str):
    if "Random" in path:
        return FileResponse(path, media_type="audio/wav")

    return FileResponse(DEPENDENCY_PROVIDER.provide_repository().provide(path), media_type="audio/wav")


@APP.get("/restore_character")
def restore_character(row_id: int, user: str, preference: str):
    LOCAL_SOCKET_CLIENT.emit("put_dummy", {"character_id": row_id, "from": user, "preference": preference})


@APP.get("/restore_ready_payload")
def restore_ready_payload(row_id: int, payload_type: ActivityVariantType, payload_service: ActivitySourceType):
    payload_manifest = json.loads(DEPENDENCY_PROVIDER.provide_repository().read(f"output/{payload_service.value}/{payload_type.value}/{row_id}/", "manifest.json"))
    LOCAL_SOCKET_CLIENT.emit("payload_done", {"priority": row_id,
                                                         "id": row_id,
                                                         "payload_type": payload_type.value,
                                                         "payload_service": payload_service.value,
                                                         "from": payload_manifest["from"],
                                                         "topic": payload_manifest["topic"],
                                                         "link": payload_manifest["link"],
                                                         "region": payload_manifest["region"],
                                                         "payload": payload_manifest["payload"]})


@LOCAL_SOCKET_CLIENT.on("bot_is_awake")
def srv_bot_is_awake():
    DEPENDENCY_PROVIDER.provide_database().restore_delayed_tasks()


@LOCAL_SOCKET_CLIENT.on("srv_get_random_theme")
def srv_get_random_theme():
    random_tasks = [f"TOPIC/{index}" for index in sorted([elem for elem in os.listdir("output/Random/TOPIC") if elem != "finalizer.py"], key=int)] + \
                   [f"MASHUP/{index}" for index in sorted([elem for elem in os.listdir("output/Random/MASHUP") if elem != "finalizer.py"], key=int)] + \
                   [f"STANDUP/{index}" for index in sorted([elem for elem in os.listdir("output/Random/STANDUP") if elem != "finalizer.py"], key=int)]

    random.shuffle(random_tasks)

    for ci in random_tasks:
        print(f"output/Random/{ci}/manifest.json")
        with open(f"output/Random/{ci}/manifest.json", encoding="UTF-8") as payload:
            payload_manifest = json.load(payload)

            LOCAL_SOCKET_CLIENT.emit("payload_done", {"priority": 2147483647,
                                                                 "id": int(ci.partition("/")[2]),
                                                                 "payload_type": ActivityVariantType(ci.partition("/")[0]).value,
                                                                 "payload_service": "Random",
                                                                 "from": payload_manifest["from"],
                                                                 "topic": payload_manifest["topic"],
                                                                 "link": payload_manifest["link"],
                                                                 "region": payload_manifest["region"],
                                                                 "payload": payload_manifest["payload"]})


LOCAL_SOCKET_CLIENT.connect("http://127.0.0.1:5000", transports="websocket")
threading.Thread(target=worker).start()
threading.Thread(target=rerun_skipped).start()
threading.Thread(target=pgdb_restore).start()
threading.Thread(target=timeout_worker, daemon=True).start()
threading.Thread(target=DEPENDENCY_PROVIDER.provide_scraper().launch, daemon=True).start()


if __name__ == "__main__":
    uvicorn.run(APP, host="0.0.0.0", port=8000)
