import os
import regex
import requests
import telebot
import time
import yt_dlp

from buttons.navigation import *
from common.settings import *
from common.strings import *

from core.types import ActivityVariantType, ActivitySourceType, OverlayVariantType


match OverlayVariantType(os.environ["OVERLAY_MODE"]):
    case OverlayVariantType.GENSHIN:
        from overlays.genshin import *
    case OverlayVariantType.STARRAIL:
        from overlays.starrail import *


bot = telebot.TeleBot(TELEGRAM_BOT_TOKEN)

user_responses = {}

keyboards_by_index = [CHARACTER_KEYS[i:i + PAGE_SIZE] for i in range(0, len(CHARACTER_KEYS), PAGE_SIZE)]


@bot.callback_query_handler(func=lambda callback: callback.data)
def callback_handler(callback):
    global keyboards_by_index

    callback_data = dict(zip(("type", "value"), callback.data.split(":")))

    if callback_data["type"] == "voice_model":
        if callback_data["value"] == "jp":
            bot.edit_message_text(chat_id=callback.message.chat.id, message_id=callback.message.id, text=INF_SELECTED_JAPANESE_VOICE_MODEL)
            user_responses[callback.from_user.id]["voice_model"] = ""
        elif callback_data["value"] == "en":
            bot.edit_message_text(chat_id=callback.message.chat.id, message_id=callback.message.id, text=INF_SELECTED_ENGLISH_VOICE_MODEL)
            user_responses[callback.from_user.id]["voice_model"] = "EN"

        character_keyboard = telebot.types.InlineKeyboardMarkup()
        for i in range(0, len(keyboards_by_index[0]), 5):
            character_keyboard.row(*(keyboards_by_index[0][i:i + 5]))

        character_keyboard.row(NEXT_PAGE_BUTTON)

        bot.send_message(callback.message.chat.id, text=INF_WAITING_FOR_CHARACTER, reply_markup=character_keyboard)
    elif callback_data["type"] == "page":
        user_responses[callback.from_user.id]["page_index"] += 1 if callback_data["value"] == "next" else -1

        indexed_keyboard = telebot.types.InlineKeyboardMarkup()
        for i in range(0, len(keyboards_by_index[user_responses[callback.from_user.id]["page_index"]]), 5):
            indexed_keyboard.row(*(keyboards_by_index[user_responses[callback.from_user.id]["page_index"]][i:i + 5]))

        if user_responses[callback.from_user.id]["page_index"] == 0:
            indexed_keyboard.row(NEXT_PAGE_BUTTON)
        elif user_responses[callback.from_user.id]["page_index"] == len(keyboards_by_index) - 1:
            indexed_keyboard.row(PREVIOUS_PAGE_BUTTON)
        else:
            indexed_keyboard.row(PREVIOUS_PAGE_BUTTON, NEXT_PAGE_BUTTON)

        bot.edit_message_text(chat_id=callback.message.chat.id, message_id=callback.message.id, text=INF_WAITING_FOR_CHARACTER, reply_markup=indexed_keyboard)
    elif callback_data["type"] == "character":
        if callback_data["value"] in ("Ахав", "Оз"):
            # FIXME: добавить поддержку со стороны клиента
            bot.send_message(callback.from_user.id, ERR_CHARACTER_NOT_AVAILABLE)
            return

        bot.edit_message_text(chat_id=callback.message.chat.id, message_id=callback.message.id, text=INF_SELECTED_CHARACTER % callback_data["value"])
        user_responses[callback.from_user.id]["character"] = CHARACTER_NAME_MATCHER[callback_data["value"]]["actor"]

        response_srv = requests.post(
            "http://localhost:8000/add_activity",
            json={
                "activity_type": ActivityVariantType.MASHUP.value,
                "activity_service": ActivitySourceType.TELEGRAM.value,
                "user": callback.from_user.username if callback.from_user.username is not None else str(callback.from_user.id),
                "text": "",
                "link": user_responses[callback.from_user.id]['link'],
                "preference": user_responses[callback.from_user.id]['character'].strip(),
                "voice_model": user_responses[callback.from_user.id]['voice_model'].strip(),
            },
        ).json()

        match response_srv["status"]:
            case "DELAYED":
                bot.send_message(callback.from_user.id, INF_DELAYED_MASHUP % str(response_srv["row_id"]))
                return
            case "ACCEPTED":
                bot.send_message(callback.from_user.id, INF_OFFERED_MASHUP % (str(response_srv["row_id"]), str(response_srv["tasks_before"]), str(response_srv["waiting_time"])))


@bot.message_handler(content_types=['text'])
def root(message):
    if message.text == "/start":
        bot.send_message(message.from_user.id, "Привет! Это бот-предложка нейрострима. Доступные команды: /topic, /mashup, /standup, /chat.")
    elif message.text == "/topic":
        response_srv = requests.get(f"http://localhost:8000/check_user_timeout?user={message.from_user.username if message.from_user.username is not None else str(message.from_user.id)}&activity_type={ActivityVariantType.TOPIC.value}").json()
        if response_srv["status"] == "HAS_COOLDOWN":
            bot.send_message(message.from_user.id, INF_COOLDOWN % str(response_srv["time_left"]))
            return

        bot.send_message(message.from_user.id, INF_WAITING_FOR_TOPIC)
        bot.register_next_step_handler(message, offered_topic)
    elif message.text == "/mashup":
        response_srv = requests.get(f"http://localhost:8000/check_user_timeout?user={message.from_user.username if message.from_user.username is not None else str(message.from_user.id)}&activity_type={ActivityVariantType.MASHUP.value}").json()
        if response_srv["status"] == "HAS_COOLDOWN":
            bot.send_message(message.from_user.id, INF_COOLDOWN % str(response_srv["time_left"]))
            return

        bot.send_message(message.from_user.id, INF_EXPECTATIONS)
        bot.send_message(message.from_user.id, INF_WAITING_FOR_LINK)
        bot.register_next_step_handler(message, offered_mashup)
    elif message.text == "/standup":
        response_srv = requests.get(f"http://localhost:8000/check_user_timeout?user={message.from_user.username if message.from_user.username is not None else str(message.from_user.id)}&activity_type={ActivityVariantType.STANDUP.value}").json()
        if response_srv["status"] == "HAS_COOLDOWN":
            bot.send_message(message.from_user.id, INF_COOLDOWN % str(response_srv["time_left"]))
            return

        bot.send_message(message.from_user.id, INF_WAITING_FOR_TOPIC)
        bot.register_next_step_handler(message, offered_standup)
    elif message.text == "/chat":
        response_srv = requests.get(f"http://localhost:8000/check_user_timeout?user={message.from_user.username if message.from_user.username is not None else str(message.from_user.id)}&activity_type={ActivityVariantType.CHAT.value}").json()
        if response_srv["status"] == "HAS_COOLDOWN":
            bot.send_message(message.from_user.id, INF_COOLDOWN % str(response_srv["time_left"]))
            return

        bot.send_message(message.from_user.id, INF_WAITING_FOR_TOPIC)
        bot.register_next_step_handler(message, offered_chat)
    else:
        bot.send_message(message.from_user.id, "Доступные команды: /topic, /mashup, /standup, /chat. Попробуй ещё раз.")


def offered_topic(message):
    topic = message.text

    if topic in DEFINED_COMMANDS:
        bot.send_message(message.from_user.id, ERR_COMMAND_LIKE_TOPIC)
        return
    elif len(regex.sub(VALID_CHARACTERS_MATCHER, "", topic)) > 0:
        bot.send_message(message.from_user.id, ERR_REGEX_MISMATCH)
        return
    elif len(topic) > MAX_TOPIC_LENGTH:
        bot.send_message(message.from_user.id, ERR_LONG_MESSAGE)
        return
    else:
        response_srv = requests.post(
            "http://localhost:8000/add_activity",
            json={
                "activity_type": ActivityVariantType.TOPIC.value,
                "activity_service": ActivitySourceType.TELEGRAM.value,
                "user": message.from_user.username if message.from_user.username is not None else str(message.from_user.id),
                "text": topic,
                "link": "",
                "preference": "",
                "voice_model": "",
            },
        ).json()

        match response_srv["status"]:
            case "DELAYED":
                bot.send_message(message.from_user.id, INF_DELAYED_TOPIC % str(response_srv["row_id"]))
                return
            case "ACCEPTED":
                bot.send_message(message.from_user.id, INF_OFFERED_TOPIC % (str(response_srv["row_id"]), str(response_srv["tasks_before"]), str(response_srv["waiting_time"])))
                return


def offered_mashup(message):
    link = message.text
    user_responses[message.from_user.id] = {}
    user_responses[message.from_user.id]["link"] = link.strip()

    response_srv = requests.get(f"http://localhost:8000/check_user_timeout?user={message.from_user.username if message.from_user.username is not None else str(message.from_user.id)}&activity_type={ActivityVariantType.MASHUP.value}").json()
    if response_srv["status"] == "HAS_COOLDOWN":
        bot.send_message(message.from_user.id, INF_COOLDOWN % str(response_srv["time_left"]))

    bot.send_message(message.from_user.id, INF_PLEASE_WAIT)
    if not any(regex.findall("youtu", link)):
        bot.send_message(message.from_user.id, ERR_NON_YT_LINK)
        return
    elif len(regex.findall("search", link)) > 0 or len(regex.findall("result", link)) > 0:
        bot.send_message(message.from_user.id, ERR_NO_SEARCH_QUERIES)
        return

    try:
        params = yt_dlp.YoutubeDL({'noplaylist': True}).extract_info(link, download=False)
    except Exception as ex:
        if "Sign in to confirm you’re not a bot." in str(ex):
            exc_text = "".join(str(ex).partition("Sign in to confirm you’re not a bot.")[:2])
            act_text = "Пояснение: следует попробовать позже (около часа), YouTube начал считать скрипт ботом."
        else:
            exc_text = str(ex)

            if "Sign in to confirm your age." in str(ex):
                act_text = "Пояснение: на видео есть отметка 18+, загрузка невозможна."
            elif "This video is not available" in str(ex):
                act_text = "Пояснение: видео недоступно по неизвестной причине."
            elif "has blocked it in your country on copyright grounds" in str(ex):
                act_text = "Пояснение: видео недоступно по причине блокировки со стороны правообладателя."
            elif "The uploader has not made this video available in your country" in str(ex):
                act_text = "Пояснение: автор видео запретил доступ к видео из этого региона."
            elif "This content is not available on this country domain due to a legal complaint" in str(ex):
                act_text = "Пояснение: видео недоступно по причине блокировки из-за юридической жалобы."
            elif "Incomplete YouTube ID" in str(e):
                act_text = "Пояснение: идентификатор видео обрезан, убедитесь в корректности ссылки."
            else:
                act_text = "Пояснение: неизвестная ошибка, но о ней уже известно :)"

        bot.send_message(message.from_user.id, ERR_WENT_WRONG % (exc_text, act_text))
        return

    is_live = params.get('is_live', False)
    yt_duration = params.get("duration", 0)
    is_age_restricted = params.get("age_limit", 0) == 18

    if is_live:
        bot.send_message(message.from_user.id, ERR_NO_LIVE_VIDEOS)
        return
    elif yt_duration > 600:
        bot.send_message(message.from_user.id, ERR_LONG_VIDEO)
        return
    elif yt_duration < 10:
        bot.send_message(message.from_user.id, ERR_SHORT_VIDEO)
        return
    elif is_age_restricted:
        bot.send_message(message.from_user.id, ERR_RESTRICTED_VIDEO)
        return

    user_responses[message.from_user.id]["page_index"] = 0

    vm_keyboard = telebot.types.InlineKeyboardMarkup()
    vm_key_jp = telebot.types.InlineKeyboardButton(text="Японская", callback_data="voice_model:jp")
    vm_key_en = telebot.types.InlineKeyboardButton(text="Английская", callback_data="voice_model:en")
    vm_keyboard.add(vm_key_jp)
    vm_keyboard.add(vm_key_en)

    bot.send_message(message.from_user.id, text=INF_WAITING_FOR_VOICE_MODEL, reply_markup=vm_keyboard)


def offered_standup(message):
    topic = message.text

    if topic in DEFINED_COMMANDS:
        bot.send_message(message.from_user.id, ERR_COMMAND_LIKE_TOPIC)
        return
    elif len(regex.sub(VALID_CHARACTERS_MATCHER, "", topic)) > 0:
        bot.send_message(message.from_user.id, ERR_REGEX_MISMATCH)
        return
    elif len(topic) > MAX_TOPIC_LENGTH:
        bot.send_message(message.from_user.id, ERR_LONG_MESSAGE)
        return
    else:
        response_srv = requests.post(
            "http://localhost:8000/add_activity",
            json={
                "activity_type": ActivityVariantType.STANDUP.value,
                "activity_service": ActivitySourceType.TELEGRAM.value,
                "user": message.from_user.username if message.from_user.username is not None else str(message.from_user.id),
                "text": topic,
                "link": "",
                "preference": "",
                "voice_model": "",
            },
        ).json()

        match response_srv["status"]:
            case "DELAYED":
                bot.send_message(message.from_user.id, INF_DELAYED_STANDUP % str(response_srv["row_id"]))
                return
            case "ACCEPTED":
                bot.send_message(message.from_user.id, INF_OFFERED_STANDUP % (str(response_srv["row_id"]), str(response_srv["tasks_before"]), str(response_srv["waiting_time"])))
                return


def offered_chat(message):
    topic = message.text

    if topic in DEFINED_COMMANDS:
        bot.send_message(message.from_user.id, ERR_COMMAND_LIKE_TOPIC)
        return

    compressed_detection = set([CHARACTER_NAME_MATCHER[character.capitalize()]["name"] for character in regex.findall(PATTERN_CHARACTER_DETECTOR, topic, flags=regex.IGNORECASE)])

    if len(regex.sub(VALID_CHARACTERS_MATCHER, "", topic)) > 0:
        bot.send_message(message.from_user.id, ERR_REGEX_MISMATCH)
        return
    elif len(topic) > MAX_TOPIC_LENGTH:
        bot.send_message(message.from_user.id, ERR_LONG_MESSAGE)
        return
    elif len(compressed_detection) < 2:
        bot.send_message(message.from_user.id, ERR_NEEDED_TWO_AT_LEAST % str(len(compressed_detection)))
        return
    else:
        response_srv = requests.post(
            "http://localhost:8000/add_activity",
            json={
                "activity_type": ActivityVariantType.CHAT.value,
                "activity_service": ActivitySourceType.TELEGRAM.value,
                "user": message.from_user.username if message.from_user.username is not None else str(message.from_user.id),
                "text": topic,
                "link": "",
                "preference": "",
                "voice_model": "",
            },
        ).json()

        match response_srv["status"]:
            case "DELAYED":
                bot.send_message(message.from_user.id, INF_DELAYED_CHAT % str(response_srv["row_id"]))
                return
            case "ACCEPTED":
                bot.send_message(message.from_user.id, INF_OFFERED_CHAT % (str(response_srv["row_id"]), str(response_srv["tasks_before"]), str(response_srv["waiting_time"])))
                return


if __name__ == "__main__":
    while True:
        try:
            print("Telegram bot is running!")
            bot.polling(non_stop=True, interval=0, timeout=65536, long_polling_timeout=65536, skip_pending=True)
        except Exception as e:
            print(e)
            bot.stop_polling()
            time.sleep(10)
