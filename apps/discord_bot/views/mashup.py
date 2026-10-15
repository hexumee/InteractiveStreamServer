import disnake

from buttons.cancel import CancelButton
from buttons.next import NextPageButton
from buttons.previous import PreviousPageButton
from buttons.submit import SubmitButton
from selects.character import CharacterSelect
from selects.voice import VoiceSelect

from common.settings import *

from core.types import EmbedViewType
from core.utils import chunk_options


class MashupView(disnake.ui.View):
    def __init__(self, owner_id: int, link: str, total_pages: int, all_options: list):
        super().__init__(timeout=300)
        self.embed_type = EmbedViewType.MASHUP

        self.owner_id = owner_id
        self.link = link

        self.voice_model: str | None = None
        self.character: str | None = None
        self.page: int = 0
        self.total_pages = total_pages
        self.message: disnake.Message | None = None
        self.finished: bool = False

        self.all_options = all_options
        self.value_to_label = {option.value: option.label for option in all_options}
        self.current_options = [option for option in chunk_options(all_options, self.page, PAGE_SIZE)]

        self.voice_select = VoiceSelect()
        self.character_select = CharacterSelect(page=self.page, total_pages=self.total_pages, options=self.current_options)

        self.add_item(self.voice_select)
        self.add_item(self.character_select)
        self.add_item(PreviousPageButton())
        self.add_item(NextPageButton())
        self.add_item(SubmitButton())
        self.add_item(CancelButton())

    async def interaction_check(self, inter: disnake.MessageInteraction) -> bool:
        if self.finished:
            await inter.response.send_message("Эта панель уже завершена.", ephemeral=True)
            return False

        if inter.author.id != self.owner_id:
            await inter.response.send_message("Нельзя взаимодействовать с чужой панелью.", ephemeral=True)
            return False

        return True

    def rebuild_character_select(self):
        self.remove_item(self.character_select)
        self.current_options = [option for option in chunk_options(self.all_options, self.page, PAGE_SIZE)]
        self.character_select = CharacterSelect(page=self.page, total_pages=self.total_pages, options=self.current_options)
        self.add_item(self.character_select)

    def build_embed(self, status_text: str | None = None) -> disnake.Embed:
        embed = disnake.Embed(title="Отправка мэшапа", description=f"Ссылка: {self.link}", color=0x8ec6d0)
        embed.add_field(name="Голосовая модель", value=self.voice_model or "Не выбрана", inline=False)
        embed.add_field(name="Персонаж", value=self.value_to_label.get(self.character, "Не выбран"), inline=False)

        if status_text:
            embed.add_field(name="Статус", value=status_text, inline=False)

        return embed

    async def refresh(self, inter: disnake.MessageInteraction):
        await inter.response.edit_message(embed=self.build_embed(), view=self)

    async def finish(self, inter: disnake.MessageInteraction, status_text: str):
        if self.finished:
            return

        self.finished = True
        await inter.edit_original_message(embed=self.build_embed(status_text=status_text), view=None)

    async def on_timeout(self):
        self.finished = True

        if self.message is not None:
            try:
                await self.message.edit(view=None)
            except disnake.HTTPException:
                pass
