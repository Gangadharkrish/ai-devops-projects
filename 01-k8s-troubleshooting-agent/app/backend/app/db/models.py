"""Database tables."""

from datetime import UTC, datetime

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class InvestigationRecord(Base):
    """One row per investigation: a short summary, not the full evidence."""

    __tablename__ = "investigations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), index=True)
    cluster: Mapped[str] = mapped_column(String(100))
    namespace: Mapped[str | None] = mapped_column(String(63), nullable=True)  # None = all namespaces
    root_cause: Mapped[str | None] = mapped_column(Text, nullable=True)  # top issue's root cause
    confidence: Mapped[int | None] = mapped_column(Integer, nullable=True)  # overall confidence
    status: Mapped[str] = mapped_column(String(20))  # success / partial / failed
    issue_count: Mapped[int] = mapped_column(Integer, default=0)
    model_used: Mapped[str | None] = mapped_column(String(200), nullable=True)
