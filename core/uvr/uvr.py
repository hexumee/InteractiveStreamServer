import threading
import socketio


class Uvr:
    def __init__(self, host: str):
        self.client = socketio.Client(engineio_logger=False, logger=False)

        self._processing_finished = threading.Event()
        self.client.on("uvr_processing_finished", self._on_processing_finished)

        self.client.connect(host, transports="websocket")
        self.client.emit("uvr_init")

    def _on_processing_finished(self):
        self._processing_finished.set()

    def set_input_file(self, path: str) -> None:
        self.client.emit("uvr_set_input_file", {"path": [path]})

    def set_output_folder(self, path: str) -> None:
        self.client.emit("uvr_set_output_folder", {"path": path})

    def set_processing_method(self, method: str) -> None:
        self.client.emit("uvr_set_processing_method", {"method": method})

    def select_stems(self, stems: list[str]) -> None:
        self.client.emit("uvr_select_stems", {"stems": stems})

    def use_gpu(self, value: bool) -> None:
        self.client.emit("uvr_use_gpu", {"value": value})

    def set_mdx_model(self, model: str) -> None:
        self.client.emit("uvr_set_mdx_model", {"model": model})

    def set_vr_model(self, model: str) -> None:
        self.client.emit("uvr_set_vr_model", {"model": model})

    def start_processing(self) -> None:
        self._processing_finished.clear()
        self.client.emit("uvr_start_processing")

    def wait(self, timeout: int | None = None) -> None:
        if not self._processing_finished.wait(timeout):
            raise TimeoutError("UVR processing timed out")
