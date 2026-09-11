import os
import shutil
from pathlib import Path
import win32api
import win32event
import win32con
from win32comext.shell import shell, shellcon

from core.base import Repository


class RamdiskRepository(Repository):
    def __init__(self, mount_point: str, size_gb: int):
        super().__init__()

        self._mount_point = mount_point
        self._size_gb = size_gb

    def initialize(self) -> None:
        if not Path(self._mount_point).exists():
            info = shell.ShellExecuteEx(
                fMask=shellcon.SEE_MASK_NOCLOSEPROCESS,
                lpVerb="runas",
                lpFile="cmd.exe",
                lpParameters=f'/c imdisk -a -o awe -s {self._size_gb}G -m {self._mount_point} -p "/fs:ntfs /q /y"',
                nShow=win32con.SW_SHOWNORMAL,
            )

            try:
                win32event.WaitForSingleObject(info["hProcess"], win32event.INFINITE)
            finally:
                win32api.CloseHandle(info["hProcess"])

        os.makedirs(fr"{self._mount_point}OBS Recordings", exist_ok=True)
        os.makedirs(fr"{self._mount_point}output", exist_ok=True)

    def prepare(self, path: str) -> None:
        os.makedirs(Path(self._mount_point).joinpath(path), exist_ok=True)

    def expand(self, path: str, file: str) -> Path:
        return Path(self._mount_point).joinpath(path).joinpath(file)

    def provide(self, path: str) -> Path:
        return Path(self._mount_point).joinpath(path)

    def list(self, path: str) -> list[str]:
        return os.listdir(Path(self._mount_point).joinpath(path))

    def exists(self, path: str, file: str, emptiness_intolerance: bool = False) -> bool:
        full_path = Path(self._mount_point).joinpath(path).joinpath(file)

        if emptiness_intolerance:
            return full_path.exists() and full_path.stat().st_size > 0

        return full_path.exists()

    def read(self, path: str, file: str) -> str:
        with open(Path(self._mount_point).joinpath(path).joinpath(file), "r", encoding="utf-8") as f:
            return "".join(f.readlines())

    def write(self, path: str, file: str, data: str | bytes) -> None:
        if isinstance(data, str):
            with open(Path(self._mount_point).joinpath(path).joinpath(file), "w", encoding="utf-8") as f:
                f.write(data)
        elif isinstance(data, bytes):
            with open(Path(self._mount_point).joinpath(path).joinpath(file), "wb") as f:
                f.write(data)

    def delete(self, path: str, entry: str) -> None:
        obj = Path(self._mount_point).joinpath(path).joinpath(entry)

        if obj.is_dir():
            shutil.rmtree(obj)
        else:
            os.remove(obj)

    def copy(self, path: str, source: str) -> None:
        shutil.copy(source, Path(self._mount_point).joinpath(path))

    def move(self, path: str, source: str) -> None:
        shutil.move(source, Path(self._mount_point).joinpath(path))

    def rename(self, path: str, file: str, new_name: str) -> None:
        os.rename(Path(self._mount_point).joinpath(path).joinpath(file), Path(self._mount_point).joinpath(path).joinpath(new_name))
