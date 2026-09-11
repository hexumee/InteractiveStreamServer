import threading
from obswebsocket import obsws, requests, events


class Obs:
    def __init__(self, host: str, port: int):
        self._client = obsws(host, port)

        self._recording_finished = threading.Event()

        self._last_registered_event = None

        try:
            self._client.connect()
            print("Connected to OBS WS API!")

            self._client.register(self._on_recording_finished, events.RecordStateChanged)
        except Exception:
            print("Unable to connect to OBS backend.")

    def _on_recording_finished(self, event: events.RecordStateChange):
        if event.datain["outputState"] == "OBS_WEBSOCKET_OUTPUT_STOPPED":
            self._last_registered_event = event
            self._recording_finished.set()

    def start_recording(self) -> None:
        self._recording_finished.clear()
        self._client.call(requests.StartRecord())

    def stop_recording(self) -> None:
        self._client.call(requests.StopRecord())

    def wait_for_results(self, timeout: int | None = None) -> None:
        if not self._recording_finished.wait(timeout):
            raise TimeoutError("Still waiting for OBS to provide results...")

        return self._last_registered_event
