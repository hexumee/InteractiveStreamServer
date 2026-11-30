import asyncio


class Rvc:
    def __init__(self, host: str):
        self._pipeline = None
        self._host = host
        print("Initialized RVC API instance!")

    def initialize(self) -> None:
        from gradio_client import Client

        try:
            self._pipeline = Client(self._host)
        except Exception as e:
            print("Unable to initialize RVC API instance!")

    async def convert(self, model_name: str, pitch: int, input_path: str, output_path: str):
        if self._pipeline is None:
            await asyncio.to_thread(self.initialize)

        await asyncio.to_thread(self._pipeline.predict,
                                    pitch,  # Pitch
                                    3,  # Filter Radius
                                    0.75,  # Search Feature Ratio
                                    1,  # Volume Envelope
                                    0.45,  # Protect Voiceless Consonants
                                    128,  # Hop Length
                                    "rmvpe",  # Pitch extraction algorithm
                                    input_path,  # Input Path
                                    output_path,  # Output Path
                                    f"logs\\{model_name}\\{model_name}.pth",  # .pth Path
                                    f"logs\\{model_name}\\{model_name}.index",  # .index Path
                                    False,  # Split Audio
                                    False,  # Autotune
                                    1,  # Autotune Strength
                                    True,  # Clean Audio
                                    0.5,  # Clean Audio Strength
                                    "WAV",  # Export format
                                    False,  # Upscale Audio
                                    None,  # F0 file
                                    "contentvec",  # Embedder model
                                    None,  # embedder_model_custom: str = None
                                    False,  # formant_shifting: bool = False
                                    1,  # formant_qfrency: float = 1.0
                                    1,  # formant_timbre: float = 1.0
                                    False,  # post_process: bool = False
                                    False,  # reverb: bool = False
                                    False,  # pitch_shift: bool = False
                                    False,  # limiter: bool = False
                                    False,  # gain: bool = False
                                    False,  # distortion: bool = False
                                    False,  # chorus: bool = False
                                    False,  # bitcrush: bool = False
                                    False,  # clipping: bool = False
                                    False,  # compressor: bool = False
                                    False,  # delay: bool = False
                                    0.5,  # reverb_room_size: float = 0.5
                                    0.5,  # reverb_damping: float = 0.5
                                    0.33,  # reverb_wet_gain: float = 0.5
                                    0.4,  # reverb_dry_gain: float = 0.5
                                    1,  # reverb_width: float = 0.5
                                    0,  # reverb_freeze_mode: float = 0.5
                                    0,  # pitch_shift_semitones: float = 0.0
                                    -6,  # limiter_threshold: float = -6
                                    0.05,  # limiter_release_time: float = 0.01
                                    0,  # gain_db: float = 0.0
                                    25,  # distortion_gain: float = 25
                                    1,  # chorus_rate: float = 1.0
                                    0.25,  # chorus_depth: float = 0.25
                                    7,  # chorus_center_delay: float = 7
                                    0,  # chorus_feedback: float = 0.0
                                    0.5,  # chorus_mix: float = 0.5
                                    8,  # bitcrush_bit_depth: int = 8
                                    -6,  # clipping_threshold: float = -6
                                    0,  # compressor_threshold: float = 0
                                    1,  # compressor_ratio: float = 1
                                    1,  # compressor_attack: float = 1.0
                                    100,  # compressor_release: float = 100
                                    0.5,  # delay_seconds: float = 0.5
                                    0,  # delay_feedback: float = 0.0
                                    0.5,  # delay_mix: float = 0.5
                                    0,  # sid: int = 0
                                    fn_index=56
                                )
