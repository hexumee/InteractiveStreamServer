from enum import Enum


class ActivityVariantType(Enum):
    NAMED_DUMMY = "NAMED_DUMMY"
    TOPIC = "TOPIC"
    MASHUP = "MASHUP"
    STANDUP = "STANDUP"
    CHAT = "CHAT"
    RANDOM = "RANDOM"


class ActivitySourceType(Enum):
    DISCORD = "Discord"
    TELEGRAM = "Telegram"
    DONATEPAY = "DonatePay"


class StatusType(Enum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    READY = "READY"
    PRESENTING = "PRESENTING"
    DONE = "DONE"
    DECLINED = "DECLINED"
    FAILED = "FAILED"
    DETACHED = "DETACHED"
    DELAYED = "DELAYED"
    SKIPPED = "SKIPPED"


class EmbedViewType(Enum):
    MASHUP = "MASHUP"
    STANDUP = "STANDUP"
    QUOTE = "QUOTE"


class ChoiceValueType(int, Enum):
    YES = 1
    NO = 0


class OverlayVariantType(Enum):
    GENSHIN = "GI"
    STARRAIL = "HSR"


class RepositoryVariantType(Enum):
    PERSISTENT = "PERSISTENT"
    RAMDISK = "RAMDISK"


# Источник: https://github.com/centrifugal/protocol/blob/f6f06e159772d8d700509f2b975c0ac573da44ba/definitions/client.proto
class CentrifugeEventType(Enum):
    CONNECT = 0
    SUBSCRIBE = 1
    PING = 7
