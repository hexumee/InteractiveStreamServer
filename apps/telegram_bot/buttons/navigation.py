from telebot.types import InlineKeyboardButton

PREVIOUS_PAGE_BUTTON = InlineKeyboardButton(text="⬅️", callback_data="page:prev")
NEXT_PAGE_BUTTON = InlineKeyboardButton(text="➡️", callback_data="page:next")
