import asyncio
import obswebsocket
import os
import socketio
import time
import uvicorn
from obswebsocket import requests as obsrequests
from core.types import StatusType
from core.providers import DEPENDENCY_PROVIDER


SOCKET_SERVER = socketio.AsyncServer(async_mode='asgi', async_handlers=True, cors_allowed_origins="*", ping_interval=30, ping_timeout=120, max_http_buffer_size=100000000)
SS_APP = socketio.ASGIApp(SOCKET_SERVER)

OBS_INSTANCE = obswebsocket.obsws("192.168.1.102", 4455)
try:
    OBS_INSTANCE.connect()
    print("Connected to OBS WS API!")
except (RuntimeError, Exception):
    print("Unable to connect to OBS backend.")


@SOCKET_SERVER.on('connect')
def handle_connect(sid, _):
    print(f"Client {sid} connected")


@SOCKET_SERVER.on('disconnect')
def handle_disconnect(sid):
    print(f"Client {sid} disconnected")


@SOCKET_SERVER.on('payload_done')
async def payload_done(_, data):
    await SOCKET_SERVER.emit("payload_done", data)


@SOCKET_SERVER.on('put_dummy')
async def put_dummy(_, data):
    await SOCKET_SERVER.emit("put_dummy", data)


@SOCKET_SERVER.on('remove_character_by_id')
async def remove_character_by_id(_, data):
    await SOCKET_SERVER.emit("remove_character_by_id", data)


@SOCKET_SERVER.on('skip_scene')
async def skip_scene(_):
    await SOCKET_SERVER.emit("skip_scene")


@SOCKET_SERVER.on('skip_by_id')
async def skip_by_id(_, data):
    await SOCKET_SERVER.emit("skip_by_id", data)


@SOCKET_SERVER.on('payload_status')
async def payload_status(_, data):
    await SOCKET_SERVER.emit("payload_status", data)


@SOCKET_SERVER.on('payload_queue_is_empty')
async def payload_queue_is_empty(_):
    await SOCKET_SERVER.emit("payload_queue_is_empty")


@SOCKET_SERVER.on("bot_is_sleeping")
async def bot_is_sleeping(_):
    await SOCKET_SERVER.emit("bot_is_sleeping")


@SOCKET_SERVER.on("start_recording")
async def start_recording(_):
    try:
        OBS_INSTANCE.call(obsrequests.StartRecord())
    except (RuntimeError, Exception):
        print("Unable to start recording as OBS is not available.")


@SOCKET_SERVER.on("stop_recording")
async def stop_recording(_, data):
    await asyncio.sleep(3)

    try:
        results = OBS_INSTANCE.call(obsrequests.StopRecord())
        await asyncio.sleep(5)

        if "outputPath" in results.datain:
            mkv_path = fr"{os.path.dirname(results.datain['outputPath'])}\{data['id']} _ {data['type']} _ {int(time.time())}.mkv"
            os.rename(results.datain["outputPath"], mkv_path)

            json_path = DEPENDENCY_PROVIDER.provide_repository().provide(f"output/{data['source']}/{data['type']}/{data['id']}/manifest.json")
            await SOCKET_SERVER.emit("add_to_uploader_queue", {"video_path": os.path.abspath(mkv_path), "manifest_path": os.path.abspath(json_path)})
    except (RuntimeError, Exception):
        print("Unable to stop recording as OBS backend is not available.")
        await asyncio.sleep(5)


@SOCKET_SERVER.on('present_scene')
def present_scene(_, data):
    DEPENDENCY_PROVIDER.provide_database().update_activity_status(data["id"], status=StatusType.PRESENTING)


@SOCKET_SERVER.on('finalize_scene')
def finalize_scene(_, data):
    DEPENDENCY_PROVIDER.provide_database().update_activity_status(data["id"], status=StatusType.DONE)


@SOCKET_SERVER.on('check_for_lost_tasks')
def check_for_lost_tasks(_, data):
    print(data["acks"])
    if len(DEPENDENCY_PROVIDER.provide_database().get_ready_tasks()) > len(data["acks"]):
        DEPENDENCY_PROVIDER.provide_database().restore_lost_tasks(data["acks"])


@SOCKET_SERVER.on('send_ping_message')
async def send_ping_message(_, data):
    await SOCKET_SERVER.emit("bot_send_ping_message", data)


@SOCKET_SERVER.on('delete_ping_message')
async def delete_ping_message(_):
    await SOCKET_SERVER.emit("bot_delete_ping_message")


@SOCKET_SERVER.on('reupload_info')
async def reupload_info(_):
    await SOCKET_SERVER.emit("bot_reupload_info")


@SOCKET_SERVER.on('reupload_faq')
async def reupload_faq(_):
    await SOCKET_SERVER.emit("bot_reupload_faq")


@SOCKET_SERVER.on('test_embed')
async def test_embed(_, data):
    await SOCKET_SERVER.emit("bot_test_embed", data)


@SOCKET_SERVER.on('notify_dialogue')
async def notify_dialogue(_, data):
    await SOCKET_SERVER.emit("bot_notify_dialogue", data)


@SOCKET_SERVER.on('notify_mashup')
async def notify_mashup(_, data):
    await SOCKET_SERVER.emit("bot_notify_mashup", data)


@SOCKET_SERVER.on('notify_support')
async def notify_support(_, data):
    await SOCKET_SERVER.emit("bot_notify_support", data)


@SOCKET_SERVER.on('notify_asu')
async def notify_asu(_, data):
    await SOCKET_SERVER.emit("bot_notify_asu", data)


@SOCKET_SERVER.on("bot_is_awake")
async def bot_is_awake(_):
    await SOCKET_SERVER.emit("bot_is_awake")


@SOCKET_SERVER.on("get_random_theme")
async def get_random_theme(_):
    await SOCKET_SERVER.emit("srv_get_random_theme")


@SOCKET_SERVER.on('show_overlay_message')
async def show_overlay_message(_, data):
    await SOCKET_SERVER.emit("show_overlay_message", data)


if __name__ == "__main__":
    uvicorn.run("sio_server:SS_APP", host="0.0.0.0", port=5000)
