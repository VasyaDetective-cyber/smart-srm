from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from src.models.models import ActivityType


def _validate_future_datetime(value: Optional[datetime]) -> Optional[datetime]:
    if value is None:
        return None
    normalized = value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
    if normalized < datetime.now(timezone.utc):
        raise ValueError("Scheduled date cannot be in the past")
    return normalized


class ActivityBase(BaseModel):
    activity_type: ActivityType
    title: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    scheduled_date: Optional[datetime] = None

    @field_validator("title", mode="before")
    @classmethod
    def normalize_title(cls, value: str) -> str:
        if not isinstance(value, str):
            return value
        value = value.strip()
        if not value:
            raise ValueError("Activity title cannot be empty")
        return value

    @field_validator("description", mode="before")
    @classmethod
    def normalize_description(cls, value: Optional[str]) -> Optional[str]:
        if isinstance(value, str):
            value = value.strip()
            return value or None
        return value

    @field_validator("scheduled_date")
    @classmethod
    def validate_scheduled_date(cls, value: Optional[datetime]) -> Optional[datetime]:
        return _validate_future_datetime(value)


class ActivityCreate(ActivityBase):
    customer_id: UUID
    deal_id: Optional[UUID] = None


class ActivityUpdate(BaseModel):
    activity_type: Optional[ActivityType] = None
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    scheduled_date: Optional[datetime] = None
    customer_id: Optional[UUID] = None
    deal_id: Optional[UUID] = None

    @model_validator(mode="before")
    @classmethod
    def reject_required_nulls(cls, data: Any) -> Any:
        if isinstance(data, dict):
            for field in ("activity_type", "title", "customer_id"):
                if field in data and data[field] is None:
                    raise ValueError(f"{field} cannot be null")
        return data

    @field_validator("title", mode="before")
    @classmethod
    def normalize_title(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        value = value.strip()
        if not value:
            raise ValueError("Activity title cannot be empty")
        return value

    @field_validator("description", mode="before")
    @classmethod
    def normalize_description(cls, value: Optional[str]) -> Optional[str]:
        if isinstance(value, str):
            value = value.strip()
            return value or None
        return value

    @field_validator("scheduled_date")
    @classmethod
    def validate_scheduled_date(cls, value: Optional[datetime]) -> Optional[datetime]:
        return _validate_future_datetime(value)


class ActivityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    customer_id: UUID
    deal_id: Optional[UUID] = None
    created_by_id: UUID
    activity_type: ActivityType
    title: str
    description: Optional[str] = None
    scheduled_date: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
