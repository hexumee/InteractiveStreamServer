import disnake


class VoiceSelect(disnake.ui.StringSelect):
    def __init__(self):
        options = [disnake.SelectOption(label="Японская", value="Японская"), disnake.SelectOption(label="Английская", value="Английская")]

        super().__init__(placeholder="Выбери голосовую модель", min_values=1, max_values=1, options=options)

    async def callback(self, inter: disnake.MessageInteraction):
        self.view.voice_model = self.values[0]
        await self.view.refresh(inter)
