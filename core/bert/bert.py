import asyncio

from transformers import pipeline


class Bert:
    def __init__(self, model_path: str):
        self._pipeline = None
        self._model_path = model_path
        print("Initialized ruBERT instance!")

    async def predict(self, text: str | list[str]):
        if self._pipeline is None:
            self._pipeline = await asyncio.to_thread(pipeline, task="sentiment-analysis", model=self._model_path, device="cuda")

        return await asyncio.to_thread(self._pipeline, text)
