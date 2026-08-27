import os
import pydub
import regex
import yt_dlp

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

    def generate_payload(self):
        DEPENDENCY_PROVIDER.provide_database().update_activity_status(self.activity_id, StatusType.IN_PROGRESS)

        params = yt_dlp.YoutubeDL({'noplaylist': True}).extract_info(self.payload_manifest_data["link"], download=False)
        yt_duration = params.get("duration", 601)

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
            "outtmpl": str(DEPENDENCY_PROVIDER.provide_repository().expand(self.payload_path, "source")),
            'noplaylist': True,
            'extractor_args': {
                'youtube': {
                    'player_client': ['default', '-tv_simply', '-android_sdkless'],
                },
            },
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "wav",
                "preferredquality": "256",
            }],
        }) as ytdl:
            ytdl.download([self.payload_manifest_data["link"]])

        os.system(f"ffmpeg.exe -y {start_point} -i {DEPENDENCY_PROVIDER.provide_repository().expand(self.payload_path, f'source.wav')} -t {MASHUP_DURATION_SECONDS} -ac 1 -ar 44100 {DEPENDENCY_PROVIDER.provide_repository().expand(self.payload_path, f'sr44100.wav')}")

        DEPENDENCY_PROVIDER.provide_uvr().set_input_file(str(DEPENDENCY_PROVIDER.provide_repository().expand(self.payload_path, "sr44100.wav")))
        DEPENDENCY_PROVIDER.provide_uvr().set_output_folder(str(DEPENDENCY_PROVIDER.provide_repository().provide(self.payload_path)))
        DEPENDENCY_PROVIDER.provide_uvr().set_processing_method("MDX")
        DEPENDENCY_PROVIDER.provide_uvr().set_mdx_model("MB-Roformer-Kim")
        DEPENDENCY_PROVIDER.provide_uvr().select_stems(["Vocals", "Instrumental"])
        DEPENDENCY_PROVIDER.provide_uvr().use_gpu(True)
        DEPENDENCY_PROVIDER.provide_uvr().start_processing()
        DEPENDENCY_PROVIDER.provide_uvr().wait()

        DEPENDENCY_PROVIDER.provide_uvr().set_input_file(str(DEPENDENCY_PROVIDER.provide_repository().expand(self.payload_path, "1_sr44100_(Vocals).wav")))
        DEPENDENCY_PROVIDER.provide_uvr().set_output_folder(str(DEPENDENCY_PROVIDER.provide_repository().expand(self.payload_path, "vr")))
        DEPENDENCY_PROVIDER.provide_uvr().set_processing_method("VR")
        DEPENDENCY_PROVIDER.provide_uvr().set_vr_model("UVR-DeEcho-DeReverb")
        DEPENDENCY_PROVIDER.provide_uvr().select_stems(["No Reverb"])
        DEPENDENCY_PROVIDER.provide_uvr().use_gpu(True)
        DEPENDENCY_PROVIDER.provide_uvr().start_processing()
        DEPENDENCY_PROVIDER.provide_uvr().wait()

        DEPENDENCY_PROVIDER.provide_repository().rename(self.payload_path, f"1_sr44100_(Instrumental).wav", f"instrumental_raw.wav")

        print(f"logs\\{self.preferred_character}{self.voice_model}\\{self.preferred_character}{self.voice_model}.pth")
        DEPENDENCY_PROVIDER.provide_rvc().convert(model_name=f"{self.preferred_character}{self.voice_model}",
                             pitch=0,
                             input_path=str(DEPENDENCY_PROVIDER.provide_repository().expand(self.payload_path, "vr\\1_1_sr44100_(Vocals)_(No Reverb).wav")),
                             output_path=str(DEPENDENCY_PROVIDER.provide_repository().expand(self.payload_path, "vocals_raw.wav")))

        duration = pydub.AudioSegment.from_file(DEPENDENCY_PROVIDER.provide_repository().expand(self.payload_path, "sr44100.wav")).duration_seconds - MASHUP_FADEOUT_SECONDS

        # Затухание
        os.system(f'ffmpeg -y -i {DEPENDENCY_PROVIDER.provide_repository().expand(self.payload_path, "vocals_raw.wav")} -af "afade=t=out:st={duration}:d={MASHUP_FADEOUT_SECONDS}" {DEPENDENCY_PROVIDER.provide_repository().expand(self.payload_path, "vocals_faded.wav")}')
        os.system(f'ffmpeg -y -i {DEPENDENCY_PROVIDER.provide_repository().expand(self.payload_path, "instrumental_raw.wav")} -af "afade=t=out:st={duration}:d={MASHUP_FADEOUT_SECONDS}" {DEPENDENCY_PROVIDER.provide_repository().expand(self.payload_path, "instrumental_faded.wav")}')

        # Нормализация громкости
        volume_adjustment_vocals = -round(pydub.AudioSegment.from_file(DEPENDENCY_PROVIDER.provide_repository().expand(self.payload_path, "vocals_faded.wav")).max_dBFS, 1)
        os.system(f'ffmpeg -y -i {DEPENDENCY_PROVIDER.provide_repository().expand(self.payload_path, "vocals_faded.wav")} -af "volume={volume_adjustment_vocals}dB" {DEPENDENCY_PROVIDER.provide_repository().expand(self.payload_path, "vocals.wav")}')

        volume_adjustment_instrumental = -round(pydub.AudioSegment.from_file(DEPENDENCY_PROVIDER.provide_repository().expand(self.payload_path, "instrumental_faded.wav")).max_dBFS, 1)
        os.system(f'ffmpeg -y -i {DEPENDENCY_PROVIDER.provide_repository().expand(self.payload_path, "instrumental_faded.wav")} -af "volume={volume_adjustment_instrumental - 12}dB" {DEPENDENCY_PROVIDER.provide_repository().expand(self.payload_path, "instrumental.wav")}')

        # Сведение
        os.system(f'ffmpeg.exe -y -i {DEPENDENCY_PROVIDER.provide_repository().expand(self.payload_path, "vocals.wav")} -i "{DEPENDENCY_PROVIDER.provide_repository().expand(self.payload_path, "instrumental.wav")}" -filter_complex "[0:0]volume=1[a];[1:0]volume=0.85[b];[a][b]amix=inputs=2:duration=longest" {DEPENDENCY_PROVIDER.provide_repository().expand(self.payload_path, "result.wav")}')

        self.payload_manifest_data["payload"].append({"actor": self.preferred_character, "phrase": f"{params.get('title')}", "vocals_path": f"{self.payload_path}vocals.wav", "instrumental_path": f"{self.payload_path}instrumental.wav", "audio_path": f"{self.payload_path}result.wav"})

        self.generate_manifest()
        self.cleanup()

        DEPENDENCY_PROVIDER.provide_database().update_activity_status(self.activity_id, StatusType.READY)
