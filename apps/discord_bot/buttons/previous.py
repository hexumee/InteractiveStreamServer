import disnake


class PreviousPageButton(disnake.ui.Button):
    def __init__(self):
        super().__init__(label="⬅️", style=disnake.ButtonStyle["secondary"])

    async def callback(self, inter: disnake.MessageInteraction):
        if self.view.page <= 0:
            return await inter.response.defer()

        self.view.page -= 1
        self.view.rebuild_character_select()

        await self.view.refresh(inter)
