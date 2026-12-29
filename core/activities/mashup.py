import asyncio
import pydub
import regex
import subprocess
import yt_dlp
from collections.abc import Callable

from core.base import Activity
from core.providers import DEPENDENCY_PROVIDER
from core.types import ActivitySourceType, ActivityVariantType, StatusType
from core.utils import seconds_to_hhmmss


MASHUP_DURATION_SECONDS = 180
MASHUP_FADEOUT_SECONDS = 5


class Mashup(Activity):
    def __init__(self, activity_id: int, activity_source: ActivitySourceType, activity_variant: ActivityVariantType, additional_info: dict) -> None:
        super().__init__(activity_id, activity_source, activity_variant, additional_info)

        self.preferred_character = additional_info.get("preferred_character", "")
        self.voice_model = additional_info.get("voice_model", "")

        self._database = DEPENDENCY_PROVIDER.provide_database()
        self._repository = DEPENDENCY_PROVIDER.provide_repository()
        self._uvr = DEPENDENCY_PROVIDER.provide_uvr()
        self._rvc = DEPENDENCY_PROVIDER.provide_rvc()

    async def generate_payload(self, *, can_use_rvc: Callable[[], bool] | None = None) -> StatusType:
        await self._database.update_activity_status(self.activity_id, StatusType.DETACHED)

        params = await asyncio.to_thread(yt_dlp.YoutubeDL({
            'noplaylist': True,
            "cookiesfrombrowser": ("firefox",),
            "js_runtimes": {
                "deno": {
                    "path": r"./bin/deno/deno.exe",
                },
            }}).extract_info, self.payload_manifest_data["link"], download=False)
        yt_duration = params.get("duration", 601)

        await self._database.update_activity_video_name(self.activity_id, params.get("title", ""))

        start_point = "-ss 00:00:00"
        found_ts = regex.findall(r"t=\d+", self.payload_manifest_data["link"])
        if found_ts != [] and yt_duration > MASHUP_DURATION_SECONDS:
            begin_ts = 0 if int(found_ts[0].partition("=")[2]) > yt_duration else int(found_ts[0].partition("=")[2])
            end_ts = begin_ts + MASHUP_DURATION_SECONDS

            if end_ts > yt_duration:
                end_ts = yt_duration
                begin_ts = end_ts - MASHUP_DURATION_SECONDS

            start_point = f"-ss {seconds_to_hhmmss(begin_ts)}"
        print(f"{start_point} as found_ts is {found_ts} and duration is {yt_duration} so {found_ts} + {MASHUP_DURATION_SECONDS} < {yt_duration}")

        with yt_dlp.YoutubeDL({
            "format": "bestaudio/best",
            "outtmpl": str(self._repository.expand(self.payload_path, "source")),
            'noplaylist': True,
            'retries': 5,
            "cookiesfrombrowser": ("firefox",),
            "js_runtimes": {
                "deno": {
                    "path": r"./bin/deno/deno.exe",
                },
            },
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "wav",
                "preferredquality": "256",
            }],
        }) as ytdl:
            await asyncio.to_thread(ytdl.download, [self.payload_manifest_data["link"]])

        await asyncio.to_thread(
            subprocess.run,
            [
                "ffmpeg",
                "-y",
                *start_point.split(),
                "-i", str(self._repository.expand(self.payload_path, "source.wav")),
                "-t", str(MASHUP_DURATION_SECONDS),
                "-ac", "1",
                "-ar", "44100",
                str(self._repository.expand(self.payload_path, "sr44100.wav")),
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )

        await self._uvr.initialize()

        await self._uvr.set_input_file(str(self._repository.expand(self.payload_path, "sr44100.wav")))
        await self._uvr.set_output_folder(str(self._repository.provide(self.payload_path)))
        await self._uvr.set_processing_method("MDX")
        await self._uvr.set_mdx_model("MB-Roformer-Kim")
        await self._uvr.select_stems(["Vocals", "Instrumental"])
        await self._uvr.use_gpu(True)
        await self._uvr.start_processing()
        await self._uvr.wait()

        await self._uvr.set_input_file(str(self._repository.expand(self.payload_path, "1_sr44100_(Vocals).wav")))
        await self._uvr.set_output_folder(str(self._repository.expand(self.payload_path, "vr")))
        await self._uvr.set_processing_method("VR")
        await self._uvr.set_vr_model("UVR-DeEcho-DeReverb")
        await self._uvr.select_stems(["No Reverb"])
        await self._uvr.use_gpu(True)
        await self._uvr.start_processing()
        await self._uvr.wait()

        self._repository.rename(self.payload_path, f"1_sr44100_(Instrumental).wav", f"instrumental_raw.wav")

        print(f"logs\\{self.preferred_character}{self.voice_model}\\{self.preferred_character}{self.voice_model}.pth")
        await self._rvc.convert(model_name=f"{self.preferred_character}{self.voice_model}",
                                pitch=0,
                                input_path=str(self._repository.expand(self.payload_path, "vr\\1_1_sr44100_(Vocals)_(No Reverb).wav")),
                                output_path=str(self._repository.expand(self.payload_path, "vocals_raw.wav")))

        audio = await asyncio.to_thread(pydub.AudioSegment.from_file, self._repository.expand(self.payload_path, "sr44100.wav"))
        duration = audio.duration_seconds - MASHUP_FADEOUT_SECONDS

        # Затухание
        await asyncio.to_thread(
            subprocess.run,
            [
                "ffmpeg",
                "-y",
                "-i", str(self._repository.expand(self.payload_path, "vocals_raw.wav")),
                "-af", f"afade=t=out:st={duration}:d={MASHUP_FADEOUT_SECONDS}",
                str(self._repository.expand(self.payload_path, "vocals_faded.wav")),
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )

        await asyncio.to_thread(
            subprocess.run,
            [
                "ffmpeg",
                "-y",
                "-i", str(self._repository.expand(self.payload_path, "instrumental_raw.wav")),
                "-af", f"afade=t=out:st={duration}:d={MASHUP_FADEOUT_SECONDS}",
                str(self._repository.expand(self.payload_path, "instrumental_faded.wav")),
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )

        # Нормализация громкости
        audio = await asyncio.to_thread(pydub.AudioSegment.from_file, self._repository.expand(self.payload_path, "vocals_faded.wav"))
        volume_adjustment_vocals = -round(audio.max_dBFS, 1)
        await asyncio.to_thread(
            subprocess.run,
            [
                "ffmpeg",
                "-y",
                "-i", str(self._repository.expand(self.payload_path, "vocals_faded.wav")),
                "-af", f"volume={volume_adjustment_vocals}dB",
                str(self._repository.expand(self.payload_path, "vocals.wav")),
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )

        audio = await asyncio.to_thread(pydub.AudioSegment.from_file, self._repository.expand(self.payload_path, "instrumental_faded.wav"))
        volume_adjustment_instrumental = -round(audio.max_dBFS, 1)
        await asyncio.to_thread(
            subprocess.run,
            [
                "ffmpeg",
                "-y",
                "-i", str(self._repository.expand(self.payload_path, "instrumental_faded.wav")),
                "-af", f"volume={volume_adjustment_instrumental - 12}dB",
                str(self._repository.expand(self.payload_path, "instrumental.wav")),
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )

        # Сведение
        await asyncio.to_thread(
            subprocess.run,
            [
                "ffmpeg.exe",
                "-y",
                "-i", str(self._repository.expand(self.payload_path, "vocals.wav")),
                "-i", str(self._repository.expand(self.payload_path, "instrumental.wav")),
                "-filter_complex", "[0:0]volume=1[a];[1:0]volume=0.85[b];[a][b]amix=inputs=2:duration=longest",
                str(self._repository.expand(self.payload_path, "result.wav")),
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )

        self.payload_manifest_data["payload"].append({"actor": self.preferred_character, "phrase": f"{params.get('title')}", "vocals_path": f"{self.payload_path}vocals.wav", "instrumental_path": f"{self.payload_path}instrumental.wav", "audio_path": f"{self.payload_path}result.wav"})

        self.generate_manifest()
        self.cleanup()

        await self._database.update_activity_status(self.activity_id, StatusType.READY)
        return StatusType.READY
