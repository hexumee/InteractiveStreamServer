from abc import ABC, abstractmethod
from pathlib import Path


class Repository(ABC):
    def __init__(self):
        pass

    @abstractmethod
    def initialize(self):
        raise NotImplementedError

    @abstractmethod
    def prepare(self, path: str) -> None:
        raise NotImplementedError

    @abstractmethod
    def expand(self, path: str, file: str) -> Path:
        raise NotImplementedError

    @abstractmethod
    def provide(self, path: str) -> Path:
        raise NotImplementedError

    @abstractmethod
    def list(self, path: str) -> list[str]:
        raise NotImplementedError

    @abstractmethod
    def exists(self, path: str, file: str, emptiness_intolerance: bool = False) -> bool:
        raise NotImplementedError

    @abstractmethod
    def read(self, path: str, file: str) -> str:
        raise NotImplementedError

    @abstractmethod
    def write(self, path: str, file: str, data: str | bytes) -> None:
        raise NotImplementedError

    @abstractmethod
    def delete(self, path: str, entry: str) -> None:
        raise NotImplementedError

    @abstractmethod
    def copy(self, path: str, source: str) -> None:
        raise NotImplementedError

    @abstractmethod
    def move(self, path: str, source: str) -> None:
        raise NotImplementedError

    @abstractmethod
    def rename(self, path: str, file: str, new_name: str) -> None:
        raise NotImplementedError
