import aiohttp
import asyncio
import edge_tts
import os
import random
import pydub
import regex
import subprocess
from collections.abc import Callable
from edge_tts.constants import TRUSTED_CLIENT_TOKEN

from core.base import Activity
from core.types import ActivitySourceType, ActivityVariantType, OverlayVariantType, StatusType
from core.providers import DEPENDENCY_PROVIDER
from core.utils import is_phrase_in_english

match OverlayVariantType(os.environ["OVERLAY_MODE"]):
    case OverlayVariantType.GENSHIN:
        from overlays.genshin import *
    case OverlayVariantType.STARRAIL:
        from overlays.starrail import *


class Standup(Activity):
    def __init__(self, activity_id: int, activity_source: ActivitySourceType, activity_variant: ActivityVariantType, additional_info: dict) -> None:
        super().__init__(activity_id, activity_source, activity_variant, additional_info)

        self.preferred_character = additional_info.get("preferred_character", "")

        self._database = DEPENDENCY_PROVIDER.provide_database()
        self._repository = DEPENDENCY_PROVIDER.provide_repository()
        self._bert = DEPENDENCY_PROVIDER.provide_bert()
        self._rvc = DEPENDENCY_PROVIDER.provide_rvc()

        # Более стабильный API
        edge_tts.communicate.WSS_URL = (
            "wss://api.msedgeservices.com/tts/cognitiveservices/websocket/v1"
            f"?Ocp-Apim-Subscription-Key={TRUSTED_CLIENT_TOKEN}"
        )

    def generate_prompt(self, use_alternative_prompt: bool) -> str:
        detected_characters = regex.findall(PATTERN_CHARACTER_DETECTOR, self.payload_manifest_data["topic"], flags=regex.IGNORECASE)
        print(f"Detected characters: {detected_characters}")
        print(f"Got character: {self.preferred_character}")

        if self.preferred_character is None or self.preferred_character == "" or self.preferred_character == "None":
            if len(detected_characters) > 0:
                self.preferred_character = detected_characters[0].capitalize()
            else:
                self.preferred_character = random.choice(list(CHARACTERS_INFO.keys()))

        if use_alternative_prompt:
            return ALT_STANDUP_PROMPT.format(f"{CHARACTER_NAME_MATCHER[self.preferred_character]['name']} ({CHARACTER_NAME_MATCHER[self.preferred_character]['description']})", self.payload_manifest_data["topic"], CHARACTER_NAME_MATCHER[self.preferred_character]['name'], CHARACTER_NAME_MATCHER[self.preferred_character]['name'])

        return STANDUP_PROMPT.format(f"{CHARACTER_NAME_MATCHER[self.preferred_character]['name']} ({CHARACTER_NAME_MATCHER[self.preferred_character]['description']})", self.payload_manifest_data["topic"], CHARACTER_NAME_MATCHER[self.preferred_character]['name'], CHARACTER_NAME_MATCHER[self.preferred_character]['name'])

    async def generate_payload(self, *, can_use_rvc: Callable[[], bool] | None = None) -> StatusType:
        await self._database.update_activity_status(self.activity_id, StatusType.IN_PROGRESS)

        lines = self.get_cached_response().split("\n")
        merge_map = {}

        for (index, line) in enumerate(lines):
            if regex.search(PATTERN_CHARACTER_NAME_DETECTOR, line, flags=regex.IGNORECASE) is not None:
                character_name = regex.match(PATTERN_CHARACTER_NAME_DETECTOR, line, flags=regex.IGNORECASE).group(0)
                character_phrase = regex.match(PATTERN_CHARACTER_PHRASE_DETECTOR, line).group(0)

                using_eng_vm = is_phrase_in_english(character_phrase)
                base_voice_model = CHARACTER_NAME_MATCHER[character_name]["base_voice_model_en"] if using_eng_vm else CHARACTER_NAME_MATCHER[character_name]["base_voice_model"]
                voice_model = CHARACTER_NAME_MATCHER[character_name]["actual_voice_model_en"] if using_eng_vm else CHARACTER_NAME_MATCHER[character_name]["actual_voice_model"]

                print(f"{index + 1}/{len(lines)} | {voice_model}: {character_phrase}")

                if character_phrase != "" and character_phrase != "...":
                    if not self._repository.exists(self.payload_path, f"raw_phrase_{index}.wav", emptiness_intolerance=True):
                        for attempt in range(6):
                            try:
                                await edge_tts.Communicate(character_phrase, base_voice_model, rate="+3%").save(self._repository.expand(self.payload_path, f"raw_phrase_{index}.wav"))
                                break
                            except (aiohttp.client_exceptions.WSServerHandshakeError, aiohttp.client_exceptions.ClientConnectorError):
                                if attempt == 5:    # attempts [0; 4] have failed
                                    raise RuntimeError("Unable to connect to Edge TTS after 5 attempts, stopping...")

                                print(f"Connection failed (attempt #{attempt+1}), delaying for 5 seconds...")
                                await asyncio.sleep(5)
                elif not self._repository.exists(self.payload_path, f"raw_phrase_{index}.wav", emptiness_intolerance=True):
                    self._repository.copy(self.payload_path, "media/silence.wav")

                    if self._repository.exists(self.payload_path, f"raw_phrase_{index}.wav"):
                        self._repository.delete(self.payload_path, f"raw_phrase_{index}.wav")

                    self._repository.rename(self.payload_path, "silence.wav", f"raw_phrase_{index}.wav")

                self.payload_manifest_data["payload"].append({"actor": CHARACTER_NAME_MATCHER[character_name]["actor"], "phrase": character_phrase, "audio_path": f"{self.payload_path}phrase_{index}.wav"})

                audio = await asyncio.to_thread(pydub.AudioSegment.from_file, self._repository.expand(self.payload_path, f"raw_phrase_{index}.wav"))
                duration = audio.duration_seconds

                if CHARACTER_NAME_MATCHER[character_name]["actor"] in merge_map:
                    merge_map[CHARACTER_NAME_MATCHER[character_name]["actor"]].append({"index": index,
                                                                                       "path": str(self._repository.expand(self.payload_path, f"raw_phrase_{index}.wav")),
                                                                                       "length": duration,
                                                                                       "silence": False if character_phrase != "" and character_phrase != "..." else True,
                                                                                       "voice_model": voice_model,
                                                                                       "transpose": CHARACTER_NAME_MATCHER[character_name]["transpose_en"] if using_eng_vm else CHARACTER_NAME_MATCHER[character_name]["transpose"]})
                else:
                    merge_map.update({CHARACTER_NAME_MATCHER[character_name]["actor"]: [{"index": index,
                                                                                         "path": str(self._repository.expand(self.payload_path, f"raw_phrase_{index}.wav")),
                                                                                         "length": duration,
                                                                                         "silence": False if character_phrase != "" and character_phrase != "..." else True,
                                                                                         "voice_model": voice_model,
                                                                                         "transpose": CHARACTER_NAME_MATCHER[character_name]["transpose_en"] if using_eng_vm else CHARACTER_NAME_MATCHER[character_name]["transpose"]}]})

        if can_use_rvc is not None and not can_use_rvc():
            await self._database.update_activity_status(self.activity_id, StatusType.DETACHED)
            return StatusType.DETACHED

        for (index, data) in zip(list(range(len(lines))), await self._bert.predict([regex.match(PATTERN_CHARACTER_PHRASE_DETECTOR, line).group(0).strip() for line in lines])):
            self.payload_manifest_data["payload"][index]["emotion"] = data["label"]

        rvc_paths = {}
        for elem in merge_map:
            out_path = str(self._repository.expand(self.payload_path, f"{elem}.wav"))
            channels = ''.join([f"[{idx}:0]" for idx in range(len(merge_map[elem]))])
            inputs = [arg for character in merge_map[elem] for arg in ("-i", character["path"])]

            await asyncio.to_thread(
                subprocess.run,
                [
                    "ffmpeg", "-y", *inputs,
                    "-filter_complex", f"{channels}concat=n={len(merge_map[elem])}:v=0:a=1[out]",
                    "-map", "[out]",
                    "-acodec", "pcm_s16le",
                    "-ar", "48000",
                    out_path,
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )

            rvc_paths.update({elem: {"path": out_path, "transpose": merge_map[elem][0]["transpose"], "voice_model": merge_map[elem][0]["voice_model"]}})

        for (index, elem) in enumerate(rvc_paths):
            await self._rvc.convert(model_name=rvc_paths[elem]["voice_model"],
                                    pitch=rvc_paths[elem]["transpose"],
                                    input_path=rvc_paths[elem]["path"],
                                    output_path=str(self._repository.expand(self.payload_path, f"merged_{elem}.wav")))

        for (index, elem) in enumerate(merge_map):
            audio = await asyncio.to_thread(pydub.AudioSegment.from_file, self._repository.expand(self.payload_path, f'merged_{elem}.wav'))
            volume_adjustment = -round(audio.max_dBFS, 1)

            offset = 0
            for wav_info in merge_map[elem]:
                if wav_info["silence"]:
                    self._repository.copy(self.payload_path, "media/silence.wav")
                    self._repository.rename(self.payload_path, "silence.wav", f"phrase_{wav_info['index']}.wav")
                else:
                    temp_ = str(self._repository.expand(self.payload_path, f"phrase_{wav_info['index']}.wav"))
                    await asyncio.to_thread(
                        subprocess.run,
                        [
                            "ffmpeg",
                            "-y",
                            "-ss", str(offset),
                            "-to", str(offset + wav_info["length"]),
                            "-i", str(self._repository.expand(self.payload_path, f"merged_{elem}.wav")),
                            "-af", f"volume={volume_adjustment}dB",
                            temp_,
                        ],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL
                    )

                offset += wav_info['length']

        self.generate_manifest()
        self.cleanup()

        await self._database.update_activity_status(self.activity_id, StatusType.READY)
        return StatusType.READY
