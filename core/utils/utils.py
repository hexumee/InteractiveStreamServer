import regex


def chunk_options(options: list, page: int, page_size: int = 25) -> list:
    start = page * page_size
    end = start + page_size

    return options[start:end]


def is_phrase_in_english(phrase: str) -> bool:
    sym_en = len(regex.findall("[A-Za-z]", phrase))
    sym_ru = len(regex.findall("[А-Яа-яЁё]", phrase))

    return sym_ru == 0 and sym_en > 0


def seconds_to_hhmmss(seconds: int) -> str:
    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)

    return "{:02}:{:02}:{:02}".format(int(hours), int(minutes), int(seconds))
