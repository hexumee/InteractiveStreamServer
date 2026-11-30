import pathlib
import random
import time
import undetected_chromedriver as uc
import selenium.webdriver.support.expected_conditions as EC
from selenium.webdriver.support.wait import WebDriverWait
from selenium.webdriver.remote.webdriver import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains


class Scraper:
    def __init__(self):
        self.profile_path = pathlib.Path("./Profile").resolve()
        self.profile_path.mkdir(parents=True, exist_ok=True)

        self.options = uc.ChromeOptions()
        self.options.add_argument("--profile-directory=Default")
        self.options.add_argument("--no-first-run")

        self.driver: uc.Chrome | None = None

    def launch(self) -> None:
        if self.driver is None:
            self.driver = uc.Chrome(options=self.options,
                                    user_data_dir=str(self.profile_path),
                                    use_subprocess=True,
                                    driver_executable_path=r"./bin/chromedriver/chromedriver.exe",
                                    patcher_force_close=True)

    def destroy(self) -> None:
        if self.driver is not None:
            self.driver.quit()
            self.driver = None

    def get_response(self, prompt: str, provider: str) -> str:
        if provider == "openai":
            self.driver.get("https://chatgpt.com/?temporary-chat=true")
            time.sleep(5)

            try:
                field = WebDriverWait(self.driver, 60).until(EC.presence_of_element_located((By.CLASS_NAME, "ProseMirror")))
                field.click()
            except Exception as _:
                print("Can't find ProseMirror!")

            for part in prompt.split('\n'):
                ActionChains(self.driver).send_keys(part).perform()
                time.sleep(random.uniform(0.06, 0.14))

                ActionChains(self.driver).key_down(Keys.SHIFT).key_down(Keys.ENTER).key_up(Keys.ENTER).key_up(Keys.SHIFT).perform()

            time.sleep(5)
            ActionChains(self.driver).key_down(Keys.ENTER).key_up(Keys.ENTER).perform()
            time.sleep(10)

            WebDriverWait(self.driver, 160).until(EC.presence_of_element_located((By.CSS_SELECTOR, 'div[data-markdown-text-style="assistant-message"]')))

            start_time = time.time()
            previous_text = ""

            while time.time() - start_time < 120:
                time.sleep(2.5)

                completion_container = WebDriverWait(self.driver, 120).until(EC.presence_of_element_located((By.CSS_SELECTOR, 'div[data-markdown-text-style="assistant-message"]')))
                current_text = completion_container.text

                if current_text != previous_text:
                    previous_text = current_text
                else:
                    text = "\n".join(
                        p.get_attribute("textContent").strip()
                        for p in completion_container.find_elements(By.CSS_SELECTOR, "p")
                    )

                    return text
        elif provider == "gemini":
            self.driver.get("https://gemini.google.com/app")
            time.sleep(5)

            try:
                field = WebDriverWait(self.driver, 60).until(EC.element_to_be_clickable((By.CLASS_NAME, "text-input-field")))
                field.click()
            except Exception as _:
                print("Can't find text-input-field!")

            for part in prompt.split('\n'):
                ActionChains(self.driver).send_keys(part).perform()
                time.sleep(random.uniform(0.06, 0.14))

                ActionChains(self.driver).key_down(Keys.SHIFT).key_down(Keys.ENTER).key_up(Keys.ENTER).key_up(Keys.SHIFT).perform()

            time.sleep(5)
            ActionChains(self.driver).key_down(Keys.ENTER).key_up(Keys.ENTER).perform()
            time.sleep(10)

            completion_container = WebDriverWait(self.driver, 160).until(EC.presence_of_element_located((By.CLASS_NAME, "markdown")))

            start_time = time.time()
            previous_text = completion_container.text

            while time.time() - start_time < 120:
                time.sleep(2.5)
                current_text = completion_container.text

                print(current_text)

                if current_text != previous_text:
                    previous_text = current_text
                else:
                    return completion_container.text
