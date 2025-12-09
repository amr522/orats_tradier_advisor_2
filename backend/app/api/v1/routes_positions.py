from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from datetime import datetime, date
from decimal import Decimal

from app.db.session import get_db
from app.db.models import Position, Symbol
from app.db.crud.crud_positions import (
    get_position, get_positions, get_positions_by_symbol, get_open_positions,
    get_positions_by_status, create_position, update_position, close_position
)
from app.db.crud.crud_symbols import get_symbol
from app.utils.enums import StrategyType, PositionStatus, ExitAction, Direction

router = APIRouter()


# Pydantic models for API responses (matching the specification)
from pydantic import BaseModel
from typing import List as ListType


class ApiPosition(BaseModel):
    id: int
    symbol: str
    symbol_type: str
    strategy_type: str
    direction: str
    expiry_date: date
    dte_at_entry: int
    dte_current: Optional[int]
    quantity: int
    entry_time: datetime
    entry_price: Decimal
    is_credit: bool
    current_price: Optional[Decimal]
    pnl_pct: Optional[Decimal]
    conviction_entry: Decimal
    advisor_component_entry: Decimal
    sentiment_score_entry: Decimal
    macro_score_entry: Decimal
    conviction_now: Optional[Decimal]
    advisor_component_now: Optional[Decimal]
    sentiment_score_now: Optional[Decimal]
    macro_score_now: Optional[Decimal]
    last_exit_action: Optional[str]
    last_exit_reason: Optional[str]
    last_exit_decided_at: Optional[datetime]
    status: str
    closed_time: Optional[datetime]
    realized_pnl_pct: Optional[Decimal]
    notes: Optional[str]


class CreatePositionRequest(BaseModel):
    recommendation_id: int
    quantity: int
    execution_price: Decimal
    execution_time: Optional[datetime]


class UpdatePositionRequest(BaseModel):
    position_id: int
    status: Optional[str]
    closed_time: Optional[datetime]
    realized_pnl_pct: Optional[Decimal]
    notes: Optional[str]


class PositionsResponse(BaseModel):
    positions: ListType[ApiPosition]


@router.get("/positions/open", response_model=PositionsResponse)
async def get_open_positions_endpoint(
    symbol: Optional[str] = Query(None, description="Filter by ticker"),
    strategy_type: Optional[str] = Query(None, description="Filter by strategy type"),
    include_closed: Optional[bool] = Query(False, description="Include closed positions as well"),
    db: Session = Depends(get_db)
):
    """
    Return all open positions.
    """
    from app.domain.services.service_positions import PositionsService

    # Use the service to handle the business logic
    positions_service = PositionsService(db)

    # Get positions from the positions service
    positions = await positions_service.get_open_positions(
        symbol=symbol,
        strategy_type=strategy_type,
        include_closed=include_closed
    )

    return PositionsResponse(positions=positions)


@router.post("/positions/execute", response_model=ApiPosition)
async def execute_recommendation(
    request: CreatePositionRequest,
    db: Session = Depends(get_db)
):
    """
    Mark a recommendation as executed to create a tracked position.
    """
    from app.domain.services.service_positions import PositionsService

    # Use the service to handle the business logic
    positions_service = PositionsService(db)

    # Mark recommendation as executed via the service
    position = await positions_service.execute_recommendation(
        recommendation_id=request.recommendation_id,
        quantity=request.quantity,
        execution_price=request.execution_price,
        execution_time=request.execution_time
    )

    return position


@router.post("/positions/update", response_model=ApiPosition)
async def update_position_endpoint(
    request: UpdatePositionRequest,
    db: Session = Depends(get_db)
):
    """
    Manual update hook for position status/notes.
    """
    from app.domain.services.service_positions import PositionsService

    # Use the service to handle the business logic
    positions_service = PositionsService(db)

    # Update position via the service
    position = await positions_service.update_position(
        request.position_id,
        status=request.status,
        closed_time=request.closed_time,
        realized_pnl_pct=request.realized_pnl_pct,
        notes=request.notes
    )

    return position
