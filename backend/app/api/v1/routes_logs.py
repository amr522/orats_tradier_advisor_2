from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from datetime import datetime

from app.db.session import get_db
from app.db.models import Log
from app.db.crud.crud_logs import (
    get_logs, get_logs_by_level, get_logs_by_source,
    get_recent_logs, create_log, get_error_logs, get_warning_logs, get_info_logs
)

router = APIRouter()


# Pydantic models for API responses (matching the specification)
from pydantic import BaseModel
from typing import List as ListType


class LogResponse(BaseModel):
    id: int
    level: str
    source: str
    message: str
    details: Optional[dict]
    created_at: datetime


class LogsResponse(BaseModel):
    logs: ListType[LogResponse]


@router.get("/logs/recent", response_model=LogsResponse)
async def get_recent_logs_endpoint(
    limit: Optional[int] = Query(50, ge=1, le=500, description="Max number of log entries (default 50, max 500)"),
    level: Optional[str] = Query(None, description="Filter by log level: INFO, WARNING, ERROR"),
    db: Session = Depends(get_db)
):
    """
    Return recent logs for the Logs tab.
    """
    if level:
        # Get logs by level
        logs = get_logs_by_level(db, level.upper(), skip=0, limit=limit)
    else:
        # Get general logs
        logs = get_logs(db, skip=0, limit=limit)

    # Convert to API format
    api_logs = []
    for log in logs:
        api_log = LogResponse(
            id=log.id,
            level=log.level,
            source=log.source,
            message=log.message,
            details=log.details,
            created_at=log.created_at
        )
        api_logs.append(api_log)

    return LogsResponse(logs=api_logs)


@router.get("/logs/llm", response_model=dict)  # Using generic dict since we don't have the LLMCall model fully defined yet
async def get_llm_logs(
    limit: Optional[int] = Query(50, ge=1, le=500, description="Max number of log entries (default 50, max 500)"),
    call_type: Optional[str] = Query(None, description="Filter by call type: NEWS_SENTIMENT, EXIT_DECISION, EXPLANATION"),
    db: Session = Depends(get_db)
):
    """
    Optional endpoint for LLM call history (if llm_calls table is used).
    """
    # Since we don't have the LLMCall model fully defined yet, returning a generic response
    # In a real implementation, we would filter by call_type and return LLM call logs
    return {
        "llm_calls": [],  # In real implementation, this would be populated with LLM call logs
        "message": "LLM calls endpoint. Actual implementation depends on LLMCall model."
    }
