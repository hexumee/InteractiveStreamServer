from transformers import pipeline


class Bert:
    def __init__(self, model_path: str):
        self.pipeline = pipeline(task="sentiment-analysis", model=model_path, device="cuda")
        print("Initialized ruBERT instance!")

    def predict(self, text: str | list[str]):
        return self.pipeline(text)
