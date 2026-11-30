import asyncio


class Bert:
    def __init__(self, model_path: str):
        self._pipeline = None
        self._model_path = model_path
        print("Initialized ruBERT instance!")

    def initialize(self) -> None:
        from transformers import pipeline
        self._pipeline = pipeline(task="sentiment-analysis", model=self._model_path, device="cuda")

    async def predict(self, text: str | list[str]):
        if self._pipeline is None:
            await asyncio.to_thread(self.initialize)

        return await asyncio.to_thread(self._pipeline, text)
