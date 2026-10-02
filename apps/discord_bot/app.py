import asyncio
import math
import locale
import os
import threading
import time
import traceback
import disnake
import pytz
import regex
import requests
import yt_dlp
from datetime import datetime, timezone
from disnake.ext import commands
from io import StringIO

from common.settings import *
from common.strings import *
from views.mashup import MashupView
from views.standup import StandupView

from core.providers import DEPENDENCY_PROVIDER
from core.types import ActivityVariantType, ActivitySourceType, ChoiceValueType, OverlayVariantType

match OverlayVariantType(os.environ["OVERLAY_MODE"]):
    case OverlayVariantType.GENSHIN:
        from overlays.genshin import *
    case OverlayVariantType.STARRAIL:
        from overlays.starrail import *


bot = commands.Bot(command_prefix="/", intents=disnake.Intents.all(), strict_localization=True, test_guilds=[int(os.environ["DISCORD_GUILD_ID"])])
bot.i18n.load(I18N_PATH)

sio = DEPENDENCY_PROVIDER.provide_sio()

TOTAL_PAGES = math.ceil(len(CHARACTER_OPTIONS) / PAGE_SIZE)

queue_channel: disnake.TextChannel
queue_message = None
pinger_message_id: int

dialogues_channel: disnake.TextChannel
supporters_channel: disnake.TextChannel
quotes_channel: disnake.TextChannel


@bot.event
async def on_ready():
    global queue_channel, dialogues_channel, supporters_channel, quotes_channel, queue_message

    await sio.connect(os.environ["SOCKETIO_SERVER_URL"], transports="websocket", headers={"identity": "discord_bot"})

    print("Discord bot is running!")

    queue_channel = bot.get_channel(QUEUE_CHANNEL_ID)
    queue_message = await queue_channel.fetch_message(QUEUE_MESSAGE_ID)

    quotes_channel = bot.get_channel(QUOTES_CHANNEL_ID)
    dialogues_channel = bot.get_channel(DIALOGUES_CHANNEL_ID)
    supporters_channel = bot.get_channel(SUPPORTERS_CHANNEL_ID)

    await bot.change_presence(activity=disnake.Activity(name="Принимает темы", type=disnake.ActivityType.playing))


# TODO: generalize character_
@commands.has_any_role(1162462099545526287, 1174333335628157032)
@bot.slash_command(name=disnake.Localized("quote", key="COMMAND_QUOTE_NAME"), description=disnake.Localized("Posts a quote", key="COMMAND_QUOTE_DESC"))
async def quote(inter: disnake.ApplicationCommandInteraction,
                text=commands.Param(name=disnake.Localized("text", key="ARG_QUOTE_TEXT_NAME"),
                                    description=disnake.Localized("Quote text", key="ARG_QUOTE_TEXT_DESC")),
                character_a=commands.Param(default="", name=disnake.Localized("character_a", key="ARG_QUOTE_CHARACTER_NAME_A"),
                                           description=disnake.Localized("Preferred character (page 1)", key="ARG_QUOTE_CHARACTER_DESC_A"),
                                           choices=CHARACTER_OPTIONS[:25]),
                character_b=commands.Param(default="", name=disnake.Localized("character_b", key="ARG_QUOTE_CHARACTER_NAME_B"),
                                           description=disnake.Localized("Preferred character (page 2)", key="ARG_QUOTE_CHARACTER_DESC_B"),
                                           choices=CHARACTER_OPTIONS[25:50]),
                character_c=commands.Param(default="", name=disnake.Localized("character_c", key="ARG_QUOTE_CHARACTER_NAME_C"),
                                           description=disnake.Localized("Preferred character (page 3)", key="ARG_QUOTE_CHARACTER_DESC_C"),
                                           choices=CHARACTER_OPTIONS[50:75]),
                character_d=commands.Param(default="", name=disnake.Localized("character_d", key="ARG_QUOTE_CHARACTER_NAME_D"),
                                           description=disnake.Localized("Preferred character (page 4)", key="ARG_QUOTE_CHARACTER_DESC_D"),
                                           choices=CHARACTER_OPTIONS[75:100]),
                character_e=commands.Param(default="", name=disnake.Localized("character_e", key="ARG_QUOTE_CHARACTER_NAME_E"),
                                           description=disnake.Localized("Preferred character (page 5)", key="ARG_QUOTE_CHARACTER_DESC_E"),
                                           choices=CHARACTER_OPTIONS[100:125]),
                character_f=commands.Param(default="", name=disnake.Localized("character_f", key="ARG_QUOTE_CHARACTER_NAME_F"),
                                           description=disnake.Localized("Preferred character (page 6)", key="ARG_QUOTE_CHARACTER_DESC_F"),
                                           choices=CHARACTER_OPTIONS[125:])
                ):
    await inter.response.defer()

    character = None
    if character_a != "":
        character = character_a
    elif character_b != "":
        character = character_b
    elif character_c != "":
        character = character_c
    elif character_d != "":
        character = character_d
    elif character_e != "":
        character = character_e
    elif character_f != "":
        character = character_f

    await quotes_channel.send(f"{text}\n(c) {character}")

    return await inter.edit_original_message(INF_POST_READY)


@bot.slash_command(name=disnake.Localized("topic", key="COMMAND_TOPIC_NAME"), description=disnake.Localized("Adds a topic to the queue", key="COMMAND_TOPIC_DESC"))
async def offer_topic(inter: disnake.ApplicationCommandInteraction,
                      topic=commands.Param(name=disnake.Localized("topic", key="ARG_TOPIC_OFFER_NAME"), description=disnake.Localized("Your topic", key="ARG_TOPIC_OFFER_DESC"))
                     ):
    await inter.response.defer()

    response_srv = (await asyncio.to_thread(requests.get, f"http://localhost:8000/check_user_timeout?user={inter.author.name}&activity_type={ActivityVariantType.TOPIC.value}")).json()
    if response_srv["status"] == "HAS_COOLDOWN":
        return await inter.edit_original_message(INF_COOLDOWN % str(response_srv["time_left"]))

    if len(regex.sub(VALID_CHARACTERS_MATCHER, "", topic)) > 0:
        return await inter.edit_original_message(ERR_REGEX_MISMATCH)
    elif len(topic) > MAX_TOPIC_LENGTH:
        return await inter.edit_original_message(ERR_LONG_MESSAGE)
    else:
        response_srv = requests.post(
            "http://localhost:8000/add_activity",
            json={
                "activity_type": ActivityVariantType.TOPIC.value,
                "activity_service": ActivitySourceType.DISCORD.value,
                "user": inter.author.name,
                "text": topic,
                "link": "",
                "preference": "",
                "voice_model": "",
            },
        ).json()

        match response_srv["status"]:
            case "DELAYED":
                return await inter.edit_original_message(INF_DELAYED_TOPIC % str(response_srv["row_id"]))
            case "ACCEPTED":
                return await inter.edit_original_message(INF_OFFERED_TOPIC % str(response_srv["row_id"]))


@bot.slash_command(name=disnake.Localized("mashup", key="COMMAND_MASHUP_NAME"), description=disnake.Localized("Adds a mashup to the queue", key="COMMAND_MASHUP_DESC"))
async def offer_mashup(inter: disnake.ApplicationCommandInteraction,
                       link=commands.Param(name=disnake.Localized("link", key="ARG_LINK_MASHUP_NAME"), description=disnake.Localized("Link to YouTube video", key="ARG_LINK_MASHUP_DESC"))
                      ):
    await inter.response.defer()

    response_srv = (await asyncio.to_thread(requests.get, f"http://localhost:8000/check_user_timeout?user={inter.author.name}&activity_type={ActivityVariantType.MASHUP.value}")).json()
    if response_srv["status"] == "HAS_COOLDOWN":
        return await inter.edit_original_message(INF_COOLDOWN % str(response_srv["time_left"]))

    if not any(regex.findall("youtu", link)):
        return await inter.edit_original_message(ERR_NON_YT_LINK)
    elif len(regex.findall("search", link)) > 0 or len(regex.findall("result", link)) > 0:
        return await inter.edit_original_message(ERR_NO_SEARCH_QUERIES)

    try:
        params = yt_dlp.YoutubeDL({'noplaylist': True}).extract_info(link, download=False)
    except Exception as e:
        if "Sign in to confirm you’re not a bot." in str(e):
            exc_text = "".join(str(e).partition("Sign in to confirm you’re not a bot.")[:2])
            act_text = "Пояснение: следует попробовать позже (около часа), YouTube начал считать скрипт ботом."
        else:
            exc_text = str(e)

            if "Sign in to confirm your age" in str(e):
                act_text = "Пояснение: на видео есть отметка 18+, загрузка невозможна."
            elif "This video is not available" in str(e):
                act_text = "Пояснение: видео недоступно по неизвестной причине."
            elif "has blocked it in your country on copyright grounds" in str(e):
                act_text = "Пояснение: видео недоступно по причине блокировки со стороны правообладателя."
            elif "The uploader has not made this video available in your country" in str(e):
                act_text = "Пояснение: автор видео запретил доступ к видео из этого региона."
            elif "This content is not available on this country domain due to a legal complaint" in str(e):
                act_text = "Пояснение: видео недоступно по причине блокировки из-за юридической жалобы."
            elif "Incomplete YouTube ID" in str(e):
                act_text = "Пояснение: идентификатор видео обрезан, убедитесь в корректности ссылки."
            else:
                act_text = "Пояснение: неизвестная ошибка, но о ней уже известно :)"

        return await inter.edit_original_message(ERR_WENT_WRONG % (exc_text, act_text))

    is_live = params.get('is_live', False)
    yt_duration = params.get("duration", 0)
    is_age_restricted = params.get("age_limit", 0) == 18

    if is_live:
        return await inter.edit_original_message(ERR_NO_LIVE_VIDEOS)
    elif yt_duration > 600:
        return await inter.edit_original_message(ERR_LONG_VIDEO)
    elif yt_duration < 10:
        return await inter.edit_original_message(ERR_SHORT_VIDEO)
    elif is_age_restricted:
        return await inter.edit_original_message(ERR_RESTRICTED_VIDEO)
    else:
        view = MashupView(owner_id=inter.author.id, link=link, total_pages=TOTAL_PAGES, all_options=CHARACTER_OPTIONS)

        await inter.edit_original_message(embed=view.build_embed(), view=view)
        msg = await inter.original_message()

        view.message = msg


@bot.slash_command(name=disnake.Localized("standup", key="COMMAND_STANDUP_NAME"), description=disnake.Localized("Adds a standup to the queue", key="COMMAND_STANDUP_DESC"))
async def offer_standup(inter: disnake.ApplicationCommandInteraction,
                        topic=commands.Param(name=disnake.Localized("topic", key="ARG_STANDUP_OFFER_NAME"), description=disnake.Localized("Standup topic", key="ARG_STANDUP_OFFER_DESC")),
                        use_explicit_character: int = commands.Param(name=disnake.Localized("use_explicit_character", key="ARG_STANDUP_EXPLICIT_NAME"),
                                                                     description=disnake.Localized("Want to use an explicit character?", key="ARG_STANDUP_EXPLICIT_DESC"),
                                                                     choices=[
                                                                         disnake.OptionChoice(disnake.Localized("Yes", key="CHOICE_YES"), ChoiceValueType.YES),
                                                                         disnake.OptionChoice(disnake.Localized("No", key="CHOICE_NO"), ChoiceValueType.NO)
                                                                     ]),
                  ):
    await inter.response.defer()

    response_srv = (await asyncio.to_thread(requests.get, f"http://localhost:8000/check_user_timeout?user={inter.author.name}&activity_type={ActivityVariantType.STANDUP.value}")).json()
    if response_srv["status"] == "HAS_COOLDOWN":
        return await inter.edit_original_message(INF_COOLDOWN % str(response_srv["time_left"]))

    if len(regex.sub(VALID_CHARACTERS_MATCHER, "", topic)) > 0:
        return await inter.edit_original_message(ERR_REGEX_MISMATCH)
    elif len(topic) > MAX_TOPIC_LENGTH:
        return await inter.edit_original_message(ERR_LONG_MESSAGE)

    if use_explicit_character:
        view = StandupView(owner_id=inter.author.id, text=topic, total_pages=TOTAL_PAGES, all_options=CHARACTER_OPTIONS)

        await inter.edit_original_message(embed=view.build_embed(), view=view)
        msg = await inter.original_message()

        view.message = msg
    else:
        response_srv = requests.post(
            "http://localhost:8000/add_activity",
            json={
                "activity_type": ActivityVariantType.STANDUP.value,
                "activity_service": ActivitySourceType.DISCORD.value,
                "user": inter.author.name,
                "text": topic,
                "link": "",
                "preference": "",
                "voice_model": "",
            },
        ).json()

        match response_srv["status"]:
            case "DELAYED":
                return await inter.edit_original_message(INF_DELAYED_STANDUP % str(response_srv["row_id"]))
            case "ACCEPTED":
                return await inter.edit_original_message(INF_OFFERED_STANDUP % str(response_srv["row_id"]))


@bot.slash_command(name=disnake.Localized("chat", key="COMMAND_CHAT_NAME"), description=disnake.Localized("Adds a chat (only characters from topic) to the queue", key="COMMAND_CHAT_DESC"))
async def offer_chat(inter: disnake.ApplicationCommandInteraction,
                     topic=commands.Param(name=disnake.Localized("topic", key="ARG_CHAT_OFFER_NAME"), description=disnake.Localized("Your topic", key="ARG_CHAT_OFFER_DESC"))
                     ):
    await inter.response.defer()

    response_srv = (await asyncio.to_thread(requests.get, f"http://localhost:8000/check_user_timeout?user={inter.author.name}&activity_type={ActivityVariantType.CHAT.value}")).json()
    if response_srv["status"] == "HAS_COOLDOWN":
        return await inter.edit_original_message(INF_COOLDOWN % str(response_srv["time_left"]))

    compressed_detection = set([CHARACTER_NAME_MATCHER[character.capitalize()]["name"] for character in regex.findall(PATTERN_CHARACTER_DETECTOR, topic, flags=regex.IGNORECASE)])

    if len(regex.sub(VALID_CHARACTERS_MATCHER, "", topic)) > 0:
        return await inter.edit_original_message(ERR_REGEX_MISMATCH)
    elif len(topic) > MAX_TOPIC_LENGTH:
        return await inter.edit_original_message(ERR_LONG_MESSAGE)
    elif len(compressed_detection) < 2:
        return await inter.edit_original_message(ERR_NEEDED_TWO_AT_LEAST % str(len(compressed_detection)))
    else:
        response_srv = requests.post(
            "http://localhost:8000/add_activity",
            json={
                "activity_type": ActivityVariantType.CHAT.value,
                "activity_service": ActivitySourceType.DISCORD.value,
                "user": inter.author.name,
                "text": topic,
                "link": "",
                "preference": "",
                "voice_model": "",
            },
        ).json()

        match response_srv["status"]:
            case "DELAYED":
                return await inter.edit_original_message(INF_DELAYED_CHAT % str(response_srv["row_id"]))
            case "ACCEPTED":
                return await inter.edit_original_message(INF_OFFERED_CHAT % str(response_srv["row_id"]))


async def update_queue(data: dict):
    global queue_channel, queue_message

    # Слои данных
    contents_ready = data["ready"]
    contents_in_progress = data["in_progress"]
    contents_pending = data["pending"]

    eta = 2
    # Примерное время ожидания
    for i in range(len(contents_ready)):
        contents_ready[i] = f"{contents_ready[i]} (через {eta} минут(ы))"
        if contents_ready[i].startswith("Тема"):
            eta += 2
        elif contents_ready[i].startswith("Мэшап"):
            eta += 3
        elif contents_ready[i].startswith("Стэндап"):
            eta += 2
        elif contents_ready[i].startswith("Беседа"):
            eta += 2

    for i in range(len(contents_in_progress)):
        contents_in_progress[i] = f"{contents_in_progress[i]} (через {eta} минут(ы))"
        if contents_in_progress[i].startswith("Тема"):
            eta += 4
        elif contents_in_progress[i].startswith("Мэшап"):
            eta += 6
        elif contents_in_progress[i].startswith("Стэндап"):
            eta += 4
        elif contents_in_progress[i].startswith("Беседа"):
            eta += 4

    for i in range(len(contents_pending)):
        contents_pending[i] = f"{contents_pending[i]} (через {eta} минут(ы))"
        if contents_pending[i].startswith("Тема"):
            eta += 4
        elif contents_pending[i].startswith("Мэшап"):
            eta += 6
        elif contents_pending[i].startswith("Стэндап"):
            eta += 4
        elif contents_pending[i].startswith("Беседа"):
            eta += 4

    if len(contents_pending) > MAX_VISIBLE_QUEUE_SIZE:
        contents_pending = contents_pending[:MAX_VISIBLE_QUEUE_SIZE] + [f"И еще осталось {len(contents_pending) - MAX_VISIBLE_QUEUE_SIZE} задач(и)"]

    # Форматирование времени
    msk_time = datetime.now(timezone.utc).astimezone(pytz.timezone("Europe/Moscow"))
    template = "%d %b %Y в %H:%M:%S (GMT+3)"

    locale.setlocale(locale.LC_ALL, 'ru_RU.UTF-8')
    last_update_time = msk_time.strftime(template)

    # Построение embedа
    embed = disnake.Embed(title="Очередь", color=0x8ec6d0)
    embed.set_author(name="НейроГеншин", icon_url="https://cdn.discordapp.com/icons/1162462099545526283/a_87e0aa664d10203017787827ead4964a.webp?size=256")
    embed.set_footer(text=f"Последнее обновление: {last_update_time}")

    embed.add_field(name=":white_check_mark: Готово", value='пусто' if len(contents_ready) == 0 else '\n'.join(contents_ready), inline=False)
    embed.add_field(name="\u200b", value='', inline=False)
    embed.add_field(name=":tools: Генерируется", value='пусто' if len(contents_in_progress) == 0 else '\n'.join(contents_in_progress), inline=False)
    embed.add_field(name="\u200b", value='', inline=False)
    embed.add_field(name=":hourglass_flowing_sand: В очереди", value='пусто' if len(contents_pending) == 0 else '\n'.join(contents_pending), inline=False)
    embed.add_field(name="\u200b", value='', inline=False)

    # Обновление
    try:
        if queue_message is not None:
            await queue_message.edit(content="", embed=embed)
        else:
            sent_message = await queue_channel.send(content="", embed=embed)
            queue_message = sent_message
    except Exception as _:
        print(traceback.format_exc())
        print("Cannot update queue! Is the bot dead?")


def request_queue() -> None:
    while True:
        time.sleep(10)

        if len(bot.guilds) == 0:
            continue

        queue_json = requests.get("http://localhost:8000/get_queue_info").json()

        contents_ready = "Готовые:\n" + '\n'.join(queue_json["ready"])
        contents_in_progress = "Генерируются:\n" + '\n'.join(queue_json["in_progress"])
        contents_pending = "В очереди:\n" + '\n'.join(queue_json["pending"])
        contents = f"{contents_ready}\n\n{contents_in_progress}\n\n{contents_pending}\n\n"
        print(f"\nОчередь:\n{contents}\n")

        asyncio.run_coroutine_threadsafe(update_queue(queue_json), bot.loop)


@sio.on("send_ping_message")
async def bot_send_ping_message(data):
    global pinger_message_id

    ping_message = ""

    if data["source"] == ActivitySourceType.DISCORD.value:
        member = disnake.utils.find(lambda m: m.name == data['from'], bot.guilds[0].members)

        if member is not None:
            ping_message = PING_ON_AIR_DISCORD % member.mention
        else:
            ping_message = PING_ON_AIR_DISCORD_GONE % data['from']
    elif data["source"] == ActivitySourceType.TELEGRAM.value:
        ping_message = PING_ON_AIR_DEFAULT % data['from']

    sent_message = await queue_channel.send(ping_message)
    pinger_message_id = sent_message.id


@sio.on("delete_ping_message")
async def bot_delete_ping_message():
    global pinger_message_id

    prev_message = await queue_channel.fetch_message(pinger_message_id)
    await prev_message.delete()


@sio.on("log_scenario")
async def bot_notify_dialogue(data):
    text = f'Сгенерирован объект #{data["row_id"]} из {data["source"]}:\n```{data["message"]}```'

    if len(text) > 2000:
        buffer = StringIO(text)
        f = disnake.File(buffer, filename=f"{data['source']}_{data['row_id']}.txt")
        await dialogues_channel.send(file=f)
    else:
        await dialogues_channel.send(text)


@sio.on("log_donation")
async def bot_notify_support(data):
    await supporters_channel.send(f'Пришел донат #{data["row_id"]} типа {data["activity_type"]} от **{data["from"]}**')


@sio.on("log_mashup")
async def bot_notify_mashup(data):
    await dialogues_channel.send(f'Пришел мэшап #{data["row_id"]} из {data["source"]}\n{data["link"]}')


if __name__ == "__main__":
    threading.Thread(target=request_queue).start()
    bot.run(DISCORD_BOT_TOKEN)
