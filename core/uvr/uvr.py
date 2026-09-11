import asyncio
import socketio


class Uvr:
    def __init__(self, host: str):
        self._client = socketio.AsyncClient(engineio_logger=False, logger=False)
        self._host = host

        self._processing_finished = asyncio.Event()
        self._client.on("uvr_processing_finished", self._on_processing_finished)

    async def initialize(self):
        if not self._client.connected:
            await self._client.connect(self. _host, transports="websocket")
            await self._client.emit("uvr_init")

    def _on_processing_finished(self):
        self._processing_finished.set()

    async def set_input_file(self, path: str) -> None:
        await self._client.emit("uvr_set_input_file", {"path": [path]})

    async def set_output_folder(self, path: str) -> None:
        await self._client.emit("uvr_set_output_folder", {"path": path})

    async def set_processing_method(self, method: str) -> None:
        await self._client.emit("uvr_set_processing_method", {"method": method})

    async def select_stems(self, stems: list[str]) -> None:
        await self._client.emit("uvr_select_stems", {"stems": stems})

    async def use_gpu(self, value: bool) -> None:
        await self._client.emit("uvr_use_gpu", {"value": value})

    async def set_mdx_model(self, model: str) -> None:
        await self._client.emit("uvr_set_mdx_model", {"model": model})

    async def set_vr_model(self, model: str) -> None:
        await self._client.emit("uvr_set_vr_model", {"model": model})

    async def start_processing(self) -> None:
        self._processing_finished.clear()
        await self._client.emit("uvr_start_processing")

    async def wait(self) -> None:
        await self._processing_finished.wait()
