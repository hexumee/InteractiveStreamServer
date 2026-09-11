from dataclasses import dataclass
from core.types import ActivityVariantType, ActivitySourceType, StatusType


@dataclass
class ActivityInfo:
    row_id: int | None
    payload_type: ActivityVariantType
    payload_service: ActivitySourceType
    user: str
    status: StatusType
    text: str | None
    link: str | None
    preference: str | None
    voice_model: str | None
    video_name: str | None


@dataclass
class TaskInfo:
    id: int
    incomplete_tasks: int
    tasks_before: int
    waiting_time: int


@dataclass
class DonationInfo:
    user: str
    comment: str
    without_fee: bool


@dataclass
class DummyInfo:
    id: int
    user: str
    preference: str
