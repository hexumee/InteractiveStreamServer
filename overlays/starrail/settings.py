import os
from dotenv import load_dotenv

load_dotenv(dotenv_path="./overlays/starrail/.env")


# Токен для Discord-бота
DISCORD_BOT_TOKEN = os.environ["DISCORD_BOT_TOKEN"]

# Токен для Telegram-бота
TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]

# Путь к файлам локализации Discord-бота
I18N_PATH = r"./overlays/starrail/locale"

# Идентификаторы для артефактов Discord
QUEUE_CHANNEL_ID = 1490371702612557834
DIALOGUES_CHANNEL_ID = 1490378307055915128
SUPPORTERS_CHANNEL_ID = 1195830157768921209
QUOTES_CHANNEL_ID = 1490375365968003295

QUEUE_MESSAGE_ID = 1525144932166275244
