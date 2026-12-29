import json
import os
import regex
from abc import ABC, abstractmethod
from collections.abc import Callable

from core.providers import DEPENDENCY_PROVIDER
from core.types import ActivityVariantType, ActivitySourceType, OverlayVariantType, StatusType

match OverlayVariantType(os.environ["OVERLAY_MODE"]):
    case OverlayVariantType.GENSHIN:
        from overlays.genshin import *
    case OverlayVariantType.STARRAIL:
        from overlays.starrail import *


PATTERN_LINE_DETECTOR = r"^[а-яА-ЯЁёa-zA-Z0-9- ]+: .*"


class Activity(ABC):
    def __init__(self, activity_id: int, activity_source: ActivitySourceType, activity_variant: ActivityVariantType, additional_info: dict) -> None:
        self.activity_id = activity_id
        self.activity_source = activity_source
        self.activity_variant = activity_variant

        self._repository = DEPENDENCY_PROVIDER.provide_repository()

        self.payload_path = f"output/{self.activity_source.value}/{self.activity_variant.value}/{self.activity_id}/"
        self._repository.prepare(self.payload_path)

        self.payload_manifest_data = {"type": self.activity_variant.value,
                                      "from": additional_info.get("from"),
                                      "topic": additional_info.get("topic", ""),
                                      "link": additional_info.get("link", ""),
                                      "region": "",
                                      "payload": []}

    def has_cached_response(self) -> bool:
        return self._repository.exists(self.payload_path, "cached_response.txt")

    def get_cached_response(self) -> str:
        return self._repository.read(self.payload_path, "cached_response.txt")

    def set_cached_response(self, response: str) -> None:
        response = response.replace("\n\n", "\n")
        print("==========================")
        print(response)
        print("==========================")

        lines = []
        for line in response.split("\n"):
            if not regex.search(PATTERN_LINE_DETECTOR, line, flags=regex.IGNORECASE):
                continue

            line = regex.sub(r"\(.+?\)", "", line)
            line = regex.sub(r'…', r'...', line)
            line = line.replace("  ", " ")

            if regex.search(PATTERN_CHARACTER_NAME_DETECTOR, line, flags=regex.IGNORECASE) is not None:
                character_name = regex.match(PATTERN_CHARACTER_NAME_DETECTOR, line, flags=regex.IGNORECASE).group(0).strip()
                character_phrase = regex.match(PATTERN_CHARACTER_PHRASE_DETECTOR, line, flags=regex.IGNORECASE).group(0).strip()

                lines.append(f"{character_name}: {character_phrase}")

        filtered_response = "\n".join(lines)
        print("==========================")
        print(filtered_response)
        print("==========================")

        if len(lines) > 0:
            self._repository.write(self.payload_path, "cached_response.txt", filtered_response)
        else:
            raise ValueError("Final response can't be empty!")

    @abstractmethod
    async def generate_payload(self, *, can_use_rvc: Callable[[], bool] | None = None) -> StatusType:
        raise NotImplementedError

    def generate_manifest(self) -> None:
        self._repository.write(self.payload_path, "manifest.json", json.dumps(self.payload_manifest_data, ensure_ascii=False, indent=4))

    def cleanup(self) -> None:
        for entry in self._repository.list(self.payload_path):
            if entry not in ("manifest.json", "cached_response.txt", "vocals.wav", "instrumental.wav", "result.wav") and not entry.startswith("phrase_"):
                self._repository.delete(self.payload_path, entry)
