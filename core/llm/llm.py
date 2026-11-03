import os

from openai import OpenAI
from google import genai


class Llm:
    def __init__(self) -> None:
        self._openai_client = OpenAI(api_key=os.environ["PROXYAPI_TOKEN"], base_url=os.environ["PROXYAPI_URL_GPT"])
        self._gemini_client = genai.Client(api_key=os.environ["PROXYAPI_TOKEN"], http_options={"base_url": os.environ["PROXYAPI_URL_GEMINI"]})
        self._unified_client = OpenAI(api_key=os.environ["PROXYAPI_TOKEN"], base_url="https://api.proxyapi.ru/v1")

        print("Connected to LLM API!")

    def make_request_gpt(self, prompt: str) -> str:
        completion = self._openai_client.chat.completions.create(
            model="gpt-6-luna",
            messages=[{"role": "user", "content": prompt}],
        )

        return completion.choices[0].message.content

    def make_request_gemini(self, prompt: str) -> str:
        response = self._gemini_client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt,
        )

        return response.text

    def make_request_deepseek(self, prompt: str) -> str:
        response = self._unified_client.chat.completions.create(
            model="deepseek/deepseek-v4-flash",
            messages=[{"role": "user", "content": prompt}],
        )

        return response.choices[0].message.content
