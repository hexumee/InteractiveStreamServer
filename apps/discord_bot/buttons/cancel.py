import disnake


class CancelButton(disnake.ui.Button):
    def __init__(self):
        super().__init__(label="Отмена", style=disnake.ButtonStyle["danger"])

    async def callback(self, inter: disnake.MessageInteraction):
        await inter.response.defer()

        cancel_text = "Запрос отменён."
        await self.view.finish(inter, cancel_text)
