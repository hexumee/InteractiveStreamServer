import disnake
import requests

from common.strings import *
from core.types import EmbedViewType, ActivityVariantType, ActivitySourceType


class SubmitButton(disnake.ui.Button):
    def __init__(self):
        super().__init__(label="Отправить", style=disnake.ButtonStyle["success"])

    async def callback(self, inter: disnake.MessageInteraction):
        await inter.response.defer()

        if self.view.embed_type == EmbedViewType.MASHUP:
            if not self.view.voice_model or not self.view.character:
                return await inter.response.send_message("Сначала выберите голосовую модель и персонажа.", ephemeral=True)

            # FIXME: добавить поддержку со стороны клиента
            if self.view.character in ["Ajaw", "Ахав", "Oz", "Оз"]:
                return await self.view.finish(inter, ERR_CHARACTER_NOT_AVAILABLE)

            voice_model = "EN" if self.view.voice_model == "Английская" else ""

            response_srv = requests.post(
                "http://localhost:8000/add_activity",
                json={
                    "activity_type": ActivityVariantType.MASHUP.value,
                    "activity_service": ActivitySourceType.DISCORD.value,
                    "user": inter.author.name,
                    "text": "",
                    "link": self.view.link,
                    "preference": self.view.character,
                    "voice_model": voice_model,
                },
            ).json()

            match response_srv["status"]:
                case "DELAYED":
                    return await self.view.finish(inter, INF_DELAYED_MASHUP % str(response_srv["row_id"]))
                case "ACCEPTED":
                    return await self.view.finish(inter, INF_OFFERED_MASHUP % str(response_srv["row_id"]))
        elif self.view.embed_type == EmbedViewType.STANDUP:
            if not self.view.character:
                return await inter.response.send_message("Сначала выберите персонажа.", ephemeral=True)

            response_srv = requests.post(
                "http://localhost:8000/add_activity",
                json={
                    "activity_type": ActivityVariantType.STANDUP.value,
                    "activity_service": ActivitySourceType.DISCORD.value,
                    "user": inter.author.name,
                    "text": self.view.text,
                    "link": "",
                    "preference": self.view.character,
                    "voice_model": "",
                },
            ).json()

            match response_srv["status"]:
                case "DELAYED":
                    return await self.view.finish(inter, INF_DELAYED_STANDUP % str(response_srv["row_id"]))
                case "ACCEPTED":
                    return await self.view.finish(inter, INF_OFFERED_STANDUP % str(response_srv["row_id"]))
        elif self.view.embed_type == EmbedViewType.QUOTE:
            if not self.view.character:
                return await inter.response.send_message("Сначала выберите персонажа.", ephemeral=True)

            await self.view.finish(inter, INF_POST_READY)

            self.view.submitted = True
            self.view.stop()
