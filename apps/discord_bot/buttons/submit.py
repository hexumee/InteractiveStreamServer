import disnake
import requests
import urllib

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

            url = f"http://localhost:8000/add_payload?payload_type={ActivityVariantType.MASHUP.value}&payload_service={ActivitySourceType.DISCORD.value}&user={inter.author.name}&text=&link={urllib.parse.quote_from_bytes(self.view.link.encode('utf-8'))}&preference={self.view.character}&voice_model={voice_model}"
            response_srv = requests.get(url).json()

            match response_srv["status"]:
                case "DELAYED":
                    return await self.view.finish(inter, INF_DELAYED_MASHUP % str(response_srv["row_id"]))
                case "ACCEPTED":
                    return await self.view.finish(inter, INF_OFFERED_MASHUP % str(response_srv["row_id"]))
        elif self.view.embed_type == EmbedViewType.STANDUP:
            if not self.view.character:
                return await inter.response.send_message("Сначала выберите персонажа.", ephemeral=True)

            url = f"http://localhost:8000/add_payload?payload_type={ActivityVariantType.STANDUP.value}&payload_service={ActivitySourceType.DISCORD.value}&user={inter.author.name}&text={urllib.parse.quote_from_bytes(self.view.text.encode('utf-8'))}&link=&preference={self.view.character}&voice_model="
            response_srv = requests.get(url).json()

            match response_srv["status"]:
                case "DELAYED":
                    return await self.view.finish(inter, INF_DELAYED_STANDUP % str(response_srv["row_id"]))
                case "ACCEPTED":
                    return await self.view.finish(inter, INF_OFFERED_STANDUP % str(response_srv["row_id"]))
