import asyncio
import json
import os
import time
import traceback

from dotenv import load_dotenv
from ffmpeg import FFmpeg
from telethon import TelegramClient
from telethon.errors import FloodWaitError
from telethon.tl.types import DocumentAttributeVideo

from core.providers import DEPENDENCY_PROVIDER
from core.types import ActivityVariantType, OverlayVariantType

from tools.fast_telethon import upload_file


video_queue = asyncio.Queue()


def progress_tracker(current, total) -> None:
    perc = f"{current * 100 / total:.1f}%"
    if not hasattr(progress_tracker, "last_perc") or progress_tracker.last_perc != perc:
        print(f"\r{perc}", end="", flush=True)
        progress_tracker.last_perc = perc


def get_length(path: str) -> int:
    ffprobe_command = FFmpeg(executable="ffprobe").input(path, print_format="json", show_format=None)
    data = json.loads(ffprobe_command.execute())

    return int(float(data["format"]["duration"]))


def get_thumbnail(path: str) -> str:
    ffmpeg_command = FFmpeg().input(path).output("pipe:1", vf="select='gte(n,1)'", vframes=1, f="image2", vcodec="mjpeg")
    thumbnail = ffmpeg_command.execute()

    thumbnail_name = f"cover_{int(time.time())}.jpg"
    repository.write(os.curdir, thumbnail_name, thumbnail)

    return repository.expand(os.curdir, thumbnail_name)


async def process_upload(client, task_data):
    video_path = task_data["video_path"]
    manifest_path = task_data["manifest_path"]

    with open(manifest_path, encoding="utf-8") as f:
        payload_info = json.load(f)

    payload_id = os.path.dirname(manifest_path).split(os.sep)[-1]
    payload_creator = payload_info["from"]
    payload_type = None
    payload_extension = None

    match ActivityVariantType(payload_info["type"]):
        case ActivityVariantType.TOPIC:
            payload_type = "Тема"
            payload_extension = payload_info["topic"]
        case ActivityVariantType.MASHUP:
            payload_type = "Мэшап"
            payload_extension = payload_info["link"]
        case ActivityVariantType.STANDUP:
            payload_type = "Стэндап"
            payload_extension = payload_info["topic"]
        case ActivityVariantType.CHAT:
            payload_type = "Беседа"
            payload_extension = payload_info["topic"]

    caption_text = f"{payload_type} #{payload_id} от **{payload_creator}**:\n{payload_extension}"
    thumbnail_path = await asyncio.to_thread(get_thumbnail, video_path)
    duration = await asyncio.to_thread(get_length, video_path)
    attrs = DocumentAttributeVideo(round_message=False, supports_streaming=True, duration=duration, w=1920, h=1080)

    match OverlayVariantType(os.environ["OVERLAY_MODE"]):
        case OverlayVariantType.GENSHIN:
            caption_text += "\n\n#нейрогеншин"
        case OverlayVariantType.STARRAIL:
            caption_text += "\n\n#нейростаррейл"

    print(f"Going to upload {video_path}")

    try:
        while True:
            try:
                with open(video_path, 'rb') as f:
                    input_file = await upload_file(client, f, progress_callback=progress_tracker, file_name=os.path.basename(video_path))
                    await client.send_file(os.environ["UPLOADER_APP_CHANNEL_ENTITY"], file=input_file, caption=caption_text, thumb=thumbnail_path, attributes=[attrs])

                repository.delete("OBS Recordings", os.path.basename(video_path))
                break
            except FloodWaitError as e:
                await asyncio.sleep(e.seconds)
    finally:
        repository.delete(os.curdir, thumbnail_path)


async def main():
    client = TelegramClient("uploader", api_id=int(os.environ["UPLOADER_APP_ID"]), api_hash=os.environ["UPLOADER_APP_TOKEN"])
    await client.start()

    recordings = repository.list("OBS Recordings")
    for file in recordings:
        if "-" in file:
            continue

        if repository.exists(fr"output\Telegram\{file.split(' _ ')[1]}\{file.split(' _ ')[0]}", "manifest.json"):
            await video_queue.put({"video_path": repository.expand("OBS Recordings", file),
                                   "manifest_path": repository.provide(fr"output\Telegram\{file.split(' _ ')[1]}\{file.split(' _ ')[0]}\manifest.json")})
        elif repository.exists(fr"output\Discord\{file.split(' _ ')[1]}\{file.split(' _ ')[0]}", "manifest.json"):
            await video_queue.put({"video_path": repository.expand("OBS Recordings", file),
                                   "manifest_path": repository.provide(fr"output\Discord\{file.split(' _ ')[1]}\{file.split(' _ ')[0]}\manifest.json")})

    while True:
        try:
            task_data = video_queue.get_nowait()
        except asyncio.QueueEmpty:
            break

        try:
            await process_upload(client, task_data)
        except Exception:
            print(traceback.format_exc())
        finally:
            video_queue.task_done()

if __name__ == "__main__":
    load_dotenv()
    repository = DEPENDENCY_PROVIDER.provide_repository()

    asyncio.run(main())
