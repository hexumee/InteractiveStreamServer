import os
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
        os.makedirs("./Profile", exist_ok=True)

        self.options = uc.ChromeOptions()
        self.options.add_argument(f"--user-data-dir={os.getcwd()}/Profile")

        self.driver: uc.Chrome | None = None

    def launch(self) -> None:
        if self.driver is None:
            self.driver = uc.Chrome(options=self.options, browser_executable_path=fr"C:\Program Files\Google\Chrome Beta\Application\chrome.exe")

    def destroy(self) -> None:
        if self.driver is not None:
            self.driver.quit()
            self.driver = None

    def get_response(self, prompt: str, provider: str) -> str:
        if provider == "openai":
            self.driver.get("https://chatgpt.com")
            time.sleep(5)

            try:
                WebDriverWait(self.driver, 60).until(EC.presence_of_element_located((By.ID, "prompt-textarea")))
            except Exception as _:
                print("Can't find prompt-textarea!")

            ActionChains(self.driver).key_down(Keys.SHIFT).key_down(Keys.ESCAPE).key_up(Keys.ESCAPE).key_up(Keys.SHIFT).perform()

            for part in prompt.split('\n'):
                if '"' in part:
                    for k in part:
                        ActionChains(self.driver).send_keys(k).perform()
                        time.sleep(random.uniform(0.03, 0.07))
                else:
                    ActionChains(self.driver).send_keys(part).perform()
                    time.sleep(random.uniform(0.03, 0.07))

                ActionChains(self.driver).key_down(Keys.SHIFT).key_down(Keys.ENTER).key_up(Keys.ENTER).key_up(Keys.SHIFT).perform()

            time.sleep(5)
            ActionChains(self.driver).key_down(Keys.ENTER).key_up(Keys.ENTER).perform()
            time.sleep(10)

            WebDriverWait(self.driver, 120).until(EC.presence_of_element_located((By.CLASS_NAME, "streaming-animation")))

            start_time = time.time()
            previous_text = ""

            while time.time() - start_time < 120:
                time.sleep(2.5)

                completion_container = WebDriverWait(self.driver, 120).until(EC.presence_of_element_located((By.CLASS_NAME, "markdown")))
                current_text = completion_container.text

                if current_text != previous_text:
                    previous_text = current_text
                else:
                    return current_text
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
