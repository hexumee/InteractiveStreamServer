import os
from dotenv import load_dotenv

load_dotenv(dotenv_path="./overlays/genshin/.env")


# Токен для Discord-бота
DISCORD_BOT_TOKEN = os.environ["DISCORD_BOT_TOKEN"]

# Токен для Telegram-бота
TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]

# Путь к файлам локализации Discord-бота
I18N_PATH = r"./overlays/genshin/locale"

# Идентификаторы для артефактов Discord
QUEUE_CHANNEL_ID = 1182060688227696782
DIALOGUES_CHANNEL_ID = 1195830064999309454
SUPPORTERS_CHANNEL_ID = 1195830157768921209
QUOTES_CHANNEL_ID = 1162462101034512545

QUEUE_MESSAGE_ID = 1250084346317246576
