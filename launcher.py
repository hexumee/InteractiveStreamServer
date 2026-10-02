import os
import subprocess
import signal
import time
import sys
from pathlib import Path
from dotenv import load_dotenv

from core.types import OverlayVariantType


processes = []


def ctrlc_handler(sig, _):
    print(f"Got signal {sig}! Waiting for processes to stop...")
    for process in reversed(processes):
        try:
            process.terminate()
        except Exception as e:
            print(e)

    time.sleep(5)

    for process in reversed(processes):
        try:
            if process.poll() is None:
                print(f"Process with PID={process.pid} was not exited gracefully! Killing it...")
                process.kill()
        except Exception as e:
            print(e)

    sys.exit(0)


if __name__ == "__main__":
    signal.signal(signal.SIGINT, ctrlc_handler)
    signal.signal(signal.SIGTERM, ctrlc_handler)

    load_dotenv()

    print(f"Launched with overlay: {os.environ['OVERLAY_MODE']}")

    if Path("pinned").exists():
        os.unlink("pinned")

    match OverlayVariantType(os.environ["OVERLAY_MODE"]):
        case OverlayVariantType.GENSHIN:
            os.symlink("pinnedGI", "pinned", target_is_directory=True)
        case OverlayVariantType.STARRAIL:
            os.symlink("pinnedHSR", "pinned", target_is_directory=True)

    commands = [
        [r".venv\Scripts\python", "./apps/socketio_server/app.py"],
        [r".venv\Scripts\python", "./apps/restapi_server/app.py"],
        [r".venv\Scripts\python", "./apps/donatepay_listener/app.py"],
        [r".venv\Scripts\python", "./apps/archive_uploader/app.py"],
        [r".venv\Scripts\python", "./apps/discord_bot/app.py"],
        [r".venv\Scripts\python", "./apps/telegram_bot/app.py"],
    ]

    for cmd in commands:
        proc = subprocess.Popen(cmd)
        processes.append(proc)
        time.sleep(10)

    try:
        while True:
            alive = any(proc.poll() is None for proc in processes)
            if not alive:
                break
            time.sleep(1)
    except KeyboardInterrupt:
        pass
