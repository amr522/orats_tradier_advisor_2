from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from decimal import Decimal
from datetime import datetime

from app.db.session import get_db
from app.db.models import Position, Symbol
from app.db.crud.crud_positions import (
    get_position, 
    get_positions, 
    get_positions_by_symbol, 
    get_open_positions as get_open_positions_db,
    get_positions_by_status
)
from app.db.crud.crud_symbols import get_symbols_by_ticker
from app.utils.enums import StrategyType, PositionStatus, ExitAction, Direction


router = APIRouter()


@router.get("/open")
async def get_open_positions(
    symbol: Optional[str] = Query(None, description="Filter by ticker"),
    include_closed: Optional[bool] = Query(False, description="Include closed positions"),
    db: Session = Depends(get_db)
):
    """
    Return all open positions (or all with include_closed=True).
    """
    if include_closed:
        positions = get_positions(db, skip=0, limit=1000)  # Get all positions up to a limit
    else:
        positions = get_open_positions_db(db)
    
    # Filter by symbol if provided
    if symbol:
        positions = [p for p in positions if p.symbol.ticker == symbol]
    
    # Convert to API response format
    position_list = []
    for pos in positions:
        position_data = {
            "id": pos.id,
            "recommendation_id": pos.recommendation_id,
            "symbol": pos.symbol.ticker,
            "symbol_type": pos.symbol.type,
            "strategy_type": pos.strategy_type,
            "direction": pos.direction,
            "expiry_date": pos.expiry_date.isoformat(),
            "dte_at_entry": pos.dte_at_entry,
            "dte_current": pos.dte_current,
            "quantity": pos.quantity,
            "entry_time": pos.entry_time.isoformat(),
            "entry_price": float(pos.entry_price),
            "is_credit": pos.is_credit,
            "current_price": float(pos.current_price) if pos.current_price else None,
            "pnl_pct": float(pos.pnl_pct) if pos.pnl_pct else None,
            "conviction_entry": float(pos.conviction_entry),
            "advisor_component_entry": float(pos.advisor_component_entry),
            "sentiment_score_entry": float(pos.sentiment_score_entry),
            "macro_score_entry": float(pos.macro_score_entry),
            "conviction_now": float(pos.conviction_now) if pos.conviction_now else None,
            "advisor_component_now": float(pos.advisor_component_now) if pos.advisor_component_now else None,
            "sentiment_score_now": float(pos.sentiment_score_now) if pos.sentiment_score_now else None,
            "macro_score_now": float(pos.macro_score_now) if pos.macro_score_now else None,
            "last_exit_action": pos.last_exit_action,
            "last_exit_reason": pos.last_exit_reason,
            "last_exit_decided_at": pos.last_exit_decided_at.isoformat() if pos.last_exit_decided_at else None,
            "status": pos.status,
            "closed_time": pos.closed_time.isoformat() if pos.closed_time else None,
            "realized_pnl_pct": float(pos.realized_pnl_pct) if pos.realized_pnl_pct else None,
            "notes": pos.notes
        }
        position_list.append(position_data)
    
    return {"positions": position_list}


@router.post("/execute")
async def execute_recommendation(
    recommendation_id: int,
    quantity: int,
    execution_price: Decimal,
    execution_time: Optional[datetime] = None,
    db: Session = Depends(get_db)
):
    """
    Mark a recommendation as executed to create a tracked position.
    """
    from app.db.crud.crud_recommendations import get_recommendation
    from app.db.crud.crud_positions import create_position_from_recommendation
    
    # Verify the recommendation exists
    recommendation = get_recommendation(db, recommendation_id)
    if not recommendation:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Recommendation not found")
    
    # Create position from the recommendation
    position = create_position_from_recommendation(
        db=db,
        recommendation_id=recommendation_id,
        quantity=quantity,
        execution_price=execution_price,
        execution_time=execution_time or datetime.utcnow()
    )
    
    # Return the created position
    return {
        "id": position.id,
        "recommendation_id": position.recommendation_id,
        "symbol": position.symbol.ticker,
        "symbol_type": position.symbol.type,
        "strategy_type": position.strategy_type,
        "direction": position.direction,
        "expiry_date": position.expiry_date.isoformat(),
        "dte_at_entry": position.dte_at_entry,
        "dte_current": position.dte_current,
        "quantity": position.quantity,
        "entry_time": position.entry_time.isoformat(),
        "entry_price": float(position.entry_price),
        "is_credit": position.is_credit,
        "current_price": float(position.current_price) if position.current_price else None,
        "pnl_pct": float(position.pnl_pct) if position.pnl_pct else None,
        "conviction_entry": float(position.conviction_entry),
        "advisor_component_entry": float(position.advisor_component_entry),
        "sentiment_score_entry": float(position.sentiment_score_entry),
        "macro_score_entry": float(position.macro_score_entry),
        "conviction_now": float(position.conviction_now) if position.conviction_now else None,
        "advisor_component_now": float(position.advisor_component_now) if position.advisor_component_now else None,
        "sentiment_score_now": float(position.sentiment_score_now) if position.sentiment_score_now else None,
        "macro_score_now": float(position.macro_score_now) if position.macro_score_now else None,
        "status": position.status,
        "last_exit_action": position.last_exit_action,
        "last_exit_reason": position.last_exit_reason,
        "last_exit_decided_at": position.last_exit_decided_at.isoformat() if position.last_exit_decided_at else None,
        "closed_time": position.closed_time.isoformat() if position.closed_time else None,
        "realized_pnl_pct": float(position.realized_pnl_pct) if position.realized_pnl_pct else None,
        "notes": position.notes
    }


@router.post("/update")
async def update_position(
    position_id: int,
    status: Optional[str] = None,
    closed_time: Optional[datetime] = None,
    realized_pnl_pct: Optional[Decimal] = None,
    notes: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    Manual update hook for position status/notes.
    """
    from app.db.crud.crud_positions import update_position_status
    
    # Update the position
    updated_position = update_position_status(
        db=db,
        position_id=position_id,
        status=status,
        closed_time=closed_time,
        realized_pnl_pct=realized_pnl_pct,
        notes=notes
    )
    
    if not updated_position:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Position not found")
    
    # Return the updated position
    return {
        "id": updated_position.id,
        "recommendation_id": updated_position.recommendation_id,
        "symbol": updated_position.symbol.ticker,
        "symbol_type": updated_position.symbol.type,
        "strategy_type": updated_position.strategy_type,
        "direction": updated_position.direction,
        "expiry_date": updated_position.expiry_date.isoformat(),
        "dte_at_entry": updated_position.dte_at_entry,
        "dte_current": updated_position.dte_current,
        "quantity": updated_position.quantity,
        "entry_time": updated_position.entry_time.isoformat(),
        "entry_price": float(updated_position.entry_price),
        "is_credit": updated_position.is_credit,
        "current_price": float(updated_position.current_price) if updated_position.current_price else None,
        "pnl_pct": float(updated_position.pnl_pct) if updated_position.pnl_pct else None,
        "conviction_entry": float(updated_position.conviction_entry),
        "advisor_component_entry": float(updated_position.advisor_component_entry),
        "sentiment_score_entry": float(updated_position.sentiment_score_entry),
        "macro_score_entry": float(updated_position.macro_score_entry),
        "conviction_now": float(updated_position.conviction_now) if updated_position.conviction_now else None,
        "advisor_component_now": float(updated_position.advisor_component_now) if updated_position.advisor_component_now else None,
        "sentiment_score_now": float(updated_position.sentiment_score_now) if updated_position.sentiment_score_now else None,
        "macro_score_now": float(updated_position.macro_score_now) if updated_position.macro_score_now else None,
        "status": updated_position.status,
        "last_exit_action": updated_position.last_exit_action,
        "last_exit_reason": updated_position.last_exit_reason,
        "last_exit_decided_at": updated_position.last_exit_decided_at.isoformat() if updated_position.last_exit_decided_at else None,
        "closed_time": updated_position.closed_time.isoformat() if updated_position.closed_time else None,
        "realized_pnl_pct": float(updated_position.realized_pnl_pct) if updated_position.realized_pnl_pct else None,
        "notes": updated_position.notes
    }
