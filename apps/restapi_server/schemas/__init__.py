from pydantic import BaseModel

from core.types import ActivitySourceType, ActivityVariantType


class AddActivityRequest(BaseModel):
    activity_type: ActivityVariantType
    activity_service: ActivitySourceType
    user: str
    text: str | None
    link: str | None
    preference: str | None
    voice_model: str | None


class PushActivityRequest(BaseModel):
    activity_id: int
    activity_type: ActivityVariantType
    activity_service: ActivitySourceType
