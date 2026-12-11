"""Investigation history: save a summary of each investigation, list recent ones.

Saving never raises: a history problem must not break an investigation.
"""

from loguru import logger
from sqlalchemy import select

from app.db import database
from app.db.models import InvestigationRecord
from app.models.history import HistoryItem
from app.models.investigation import InvestigateResponse

HISTORY_LIMIT = 20


def save_result(response: InvestigateResponse, cluster: str) -> int | None:
    """Store the outcome of a finished investigation. Returns the row id (None if not saved)."""
    diagnosis = response.diagnosis
    if response.ai_skipped:
        root_cause = "Cluster appears healthy"
    elif diagnosis and diagnosis.issues:
        root_cause = diagnosis.issues[0].root_cause  # issues are ordered most severe first
    elif diagnosis:
        root_cause = "No problems found"
    else:
        root_cause = "AI analysis failed" if "ai" in response.errors else None
    return _save(
        InvestigationRecord(
            cluster=cluster,
            namespace=response.investigation.namespace,
            root_cause=root_cause,
            confidence=diagnosis.overall_confidence if diagnosis and not response.ai_skipped else None,
            status=response.status,
            issue_count=len(diagnosis.issues) if diagnosis else 0,
            model_used=response.model_used,
        )
    )


def save_failure(cluster: str, namespace: str | None, message: str) -> int | None:
    """Store an investigation that could not run (e.g. cluster unreachable)."""
    return _save(
        InvestigationRecord(cluster=cluster, namespace=namespace, root_cause=message, status="failed", issue_count=0)
    )


def _save(record: InvestigationRecord) -> int | None:
    try:
        with database.get_session() as session:
            session.add(record)
            session.commit()
            return record.id
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not save investigation history ({}): {}", type(exc).__name__, str(exc)[:200])
        return None


def recent(limit: int = HISTORY_LIMIT) -> list[HistoryItem]:
    """Most recent investigations first. Raises RuntimeError if the database is unavailable."""
    with database.get_session() as session:
        rows = session.scalars(
            select(InvestigationRecord)
            .order_by(InvestigationRecord.timestamp.desc(), InvestigationRecord.id.desc())
            .limit(limit)
        ).all()
        return [HistoryItem.model_validate(row) for row in rows]
