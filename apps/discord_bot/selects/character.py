import disnake


class CharacterSelect(disnake.ui.StringSelect):
    def __init__(self, page: int, total_pages: int, options: list):
        super().__init__(placeholder=f"Выбери персонажа (страница {page + 1} из {total_pages})", min_values=1, max_values=1, options=options)

        self.page = page

    async def callback(self, inter: disnake.MessageInteraction):
        self.view.character = self.values[0]
        await self.view.refresh(inter)
