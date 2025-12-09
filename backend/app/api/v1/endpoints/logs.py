from typing import Optional, List
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db.crud.crud_logs import (
    get_logs,
    get_logs_by_level,
)

router = APIRouter()


class LogResponse(BaseModel):
    id: int
    level: str
    source: str
    message: str
    details: Optional[dict]
    created_at: datetime


class LogsResponse(BaseModel):
    logs: List[LogResponse]


@router.get("/recent", response_model=LogsResponse)
async def get_recent_logs_endpoint(
    limit: Optional[int] = Query(50, ge=1, le=500, description="Max number of log entries (default 50, max 500)"),
    level: Optional[str] = Query(None, description="Filter by log level: INFO, WARNING, ERROR"),
    db: Session = Depends(get_db),
):
    """
    Return recent logs for the Logs tab.
    """
    if level:
        logs = get_logs_by_level(db, level.upper(), skip=0, limit=limit)
    else:
        logs = get_logs(db, skip=0, limit=limit)

    api_logs = [
        LogResponse(
            id=log.id,
            level=log.level,
            source=log.source,
            message=log.message,
            details=log.details,
            created_at=log.created_at,
        )
        for log in logs
    ]

    return LogsResponse(logs=api_logs)
