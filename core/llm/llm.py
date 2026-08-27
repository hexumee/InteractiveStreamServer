import os

from openai import OpenAI
from google import genai


class Llm:
    def __init__(self) -> None:
        self.openai_client = OpenAI(api_key=os.environ["PROXYAPI_TOKEN"], base_url=os.environ["PROXYAPI_URL_GPT"])
        self.gemini_client = genai.Client(api_key=os.environ["PROXYAPI_TOKEN"], http_options={"base_url": os.environ["PROXYAPI_URL_GEMINI"]})

        print("Connected to LLM API!")

    def make_prompt_gpt(self, prompt: str) -> str:
        completion = self.openai_client.chat.completions.create(
            model="gpt-5.4-mini",
            messages=[{"role": "user", "content": prompt}],
        )

        return completion.choices[0].message.content

    def make_prompt_gemini(self, prompt: str) -> str:
        response = self.gemini_client.models.generate_content(
            model="gemini-3.5-flash",
            contents=prompt,
        )

        return response.text
