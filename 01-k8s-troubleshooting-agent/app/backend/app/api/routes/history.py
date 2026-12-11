from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import current_user
from app.models.history import HistoryItem
from app.services import history_service

router = APIRouter(tags=["history"], dependencies=[Depends(current_user)])


@router.get("/history", response_model=list[HistoryItem])
def history() -> list[HistoryItem]:
    """The 20 most recent investigations, newest first."""
    try:
        return history_service.recent()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail="Investigation history is not available") from exc
