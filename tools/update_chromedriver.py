import json
import os
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent.parent
DRIVER_PATH = PROJECT_DIR / "bin" / "chromedriver" / "chromedriver.exe"

API = "https://googlechromelabs.github.io/chrome-for-testing"

CHROME_PATHS = [
    Path(os.environ.get("PROGRAMFILES", "C:/Program Files")) / "Google/Chrome/Application/chrome.exe",
    Path(os.environ.get("PROGRAMFILES(X86)", "C:/Program Files (x86)")) / "Google/Chrome/Application/chrome.exe",
    Path(os.environ["LOCALAPPDATA"]) / "Google/Chrome/Application/chrome.exe",
]


def get_chrome():
    for path in CHROME_PATHS:
        if not path.is_file():
            continue

        escaped = str(path).replace("'", "''")

        result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                                         f"(Get-Item -LiteralPath '{escaped}').VersionInfo.ProductVersion",
                                     ],
            capture_output=True, text=True, timeout=10, check=True
        )

        return path, result.stdout.strip()

    raise RuntimeError("Is Chrome installed on this machine?")


def get_json(url):
    with urllib.request.urlopen(url, timeout=20) as response:
        return json.load(response)


def find_driver(chrome_version):
    parts = chrome_version.split(".")
    major = parts[0]
    build = ".".join(parts[:3])

    data = get_json(f"{API}/latest-patch-versions-per-build-with-downloads.json")

    entry = data["builds"].get(build)
    if entry is None:
        data = get_json(f"{API}/latest-versions-per-milestone-with-downloads.json")
        entry = data["milestones"].get(major)

    if entry is None:
        raise RuntimeError(f"Can't find ChromeDriver for Chrome v{chrome_version}")

    for item in entry["downloads"]["chromedriver"]:
        if item["platform"] == "win64":
            return entry["version"], item["url"]

    raise RuntimeError("ChromeDriver for Win64 is not available")


if __name__ == "__main__":
    chrome_path, chrome_version = get_chrome()
    driver_version, url = find_driver(chrome_version)

    print(f"Chrome: {chrome_version}")
    print(f"Executable path: {chrome_path}")

    print(f"\nChromeDriver: {driver_version}")
    print(f"URL: {url}\n")

    DRIVER_PATH.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        archive = temp / "chromedriver.zip"

        print("Downloading ChromeDriver...")

        with urllib.request.urlopen(url, timeout=60) as response:
            with archive.open("wb") as output:
                shutil.copyfileobj(response, output)

        with zipfile.ZipFile(archive) as z:
            name = next((n for n in z.namelist() if n.endswith("/chromedriver.exe")), None)
            if name is None:
                raise RuntimeError("chromedriver.exe is not in the archive")

            extracted = temp / "chromedriver.exe"

            with z.open(name) as source:
                with extracted.open("wb") as target:
                    shutil.copyfileobj(source, target)

        result = subprocess.run([str(extracted), "--version"], capture_output=True, text=True, timeout=15, check=True)
        print("Downloaded ChromeDriver version:", result.stdout.strip())

        shutil.move(str(extracted), str(DRIVER_PATH))
