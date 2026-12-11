"""Response model for GET /history."""

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator


class HistoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    timestamp: datetime
    cluster: str
    namespace: str | None
    root_cause: str | None
    confidence: int | None
    status: Literal["success", "partial", "failed"]
    issue_count: int
    model_used: str | None

    @field_validator("timestamp")
    @classmethod
    def assume_utc(cls, value: datetime) -> datetime:
        # SQLite does not store the timezone; we always save UTC
        return value if value.tzinfo else value.replace(tzinfo=UTC)
