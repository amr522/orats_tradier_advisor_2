from typing import List, Optional
from datetime import datetime, date
from decimal import Decimal
from sqlalchemy.orm import Session
from app.db.models import Position
from app.utils.enums import StrategyType, PositionStatus, ExitAction, Direction


def get_position(db: Session, position_id: int) -> Optional[Position]:
    """Get a position by ID"""
    return db.query(Position).filter(Position.id == position_id).first()


def get_position_by_recommendation(db: Session, recommendation_id: int) -> Optional[Position]:
    """Get a position by recommendation ID"""
    return db.query(Position).filter(Position.recommendation_id == recommendation_id).first()


def get_positions(db: Session, skip: int = 0, limit: int = 100) -> List[Position]:
    """Get positions with pagination"""
    return db.query(Position).order_by(Position.entry_time.desc()).offset(skip).limit(limit).all()


def get_positions_by_symbol(db: Session, symbol_id: int, skip: int = 0, limit: int = 100) -> List[Position]:
    """Get positions for a specific symbol with pagination"""
    return db.query(Position).filter(Position.symbol_id == symbol_id).order_by(Position.entry_time.desc()).offset(skip).limit(limit).all()


def get_positions_by_status(db: Session, status: PositionStatus, skip: int = 0, limit: int = 100) -> List[Position]:
    """Get positions by status with pagination"""
    return db.query(Position).filter(Position.status == status.value).order_by(Position.entry_time.desc()).offset(skip).limit(limit).all()


def get_open_positions(db: Session) -> List[Position]:
    """Get all open positions"""
    return db.query(Position).filter(Position.status == PositionStatus.OPEN.value).all()


def get_positions_by_strategy_type(db: Session, strategy_type: StrategyType, skip: int = 0, limit: int = 100) -> List[Position]:
    """Get positions by strategy type with pagination"""
    return db.query(Position).filter(Position.strategy_type == strategy_type.value).order_by(Position.entry_time.desc()).offset(skip).limit(limit).all()


def create_position(
    db: Session,
    recommendation_id: Optional[int],
    symbol_id: int,
    strategy_type: StrategyType,
    direction: Direction,
    expiry_date: date,
    dte_at_entry: int,
    quantity: int,
    entry_time: datetime,
    entry_price: Decimal,
    is_credit: bool,
    conviction_entry: Decimal,
    advisor_component_entry: Decimal,
    sentiment_score_entry: Decimal,
    macro_score_entry: Decimal,
    status: PositionStatus = PositionStatus.OPEN,
    current_price: Optional[Decimal] = None,
    pnl_pct: Optional[Decimal] = None,
    dte_current: Optional[int] = None,
    conviction_now: Optional[Decimal] = None,
    advisor_component_now: Optional[Decimal] = None,
    sentiment_score_now: Optional[Decimal] = None,
    macro_score_now: Optional[Decimal] = None,
    last_exit_action: Optional[ExitAction] = None,
    last_exit_reason: Optional[str] = None,
    last_exit_decided_at: Optional[datetime] = None,
    closed_time: Optional[datetime] = None,
    realized_pnl_pct: Optional[Decimal] = None,
    notes: Optional[str] = None
) -> Position:
    """Create a new position"""
    db_position = Position(
        recommendation_id=recommendation_id,
        symbol_id=symbol_id,
        strategy_type=strategy_type.value,
        direction=direction.value,
        expiry_date=expiry_date,
        dte_at_entry=dte_at_entry,
        quantity=quantity,
        entry_time=entry_time,
        entry_price=entry_price,
        is_credit=is_credit,
        current_price=current_price,
        pnl_pct=pnl_pct,
        dte_current=dte_current,
        conviction_entry=conviction_entry,
        advisor_component_entry=advisor_component_entry,
        sentiment_score_entry=sentiment_score_entry,
        macro_score_entry=macro_score_entry,
        conviction_now=conviction_now,
        advisor_component_now=advisor_component_now,
        sentiment_score_now=sentiment_score_now,
        macro_score_now=macro_score_now,
        last_exit_action=last_exit_action.value if last_exit_action else None,
        last_exit_reason=last_exit_reason,
        last_exit_decided_at=last_exit_decided_at,
        status=status.value,
        closed_time=closed_time,
        realized_pnl_pct=realized_pnl_pct,
        notes=notes
    )
    db.add(db_position)
    db.commit()
    db.refresh(db_position)
    return db_position


def create_position_from_recommendation(
    db: Session,
    recommendation_id: int,
    quantity: int,
    execution_price: Decimal,
    execution_time: datetime
) -> Optional[Position]:
    """
    Helper to create a Position from an existing Recommendation.
    """
    from app.db.crud.crud_recommendations import get_recommendation

    recommendation = get_recommendation(db, recommendation_id)
    if not recommendation:
        return None

    return create_position(
        db=db,
        recommendation_id=recommendation.id,
        symbol_id=recommendation.symbol_id,
        strategy_type=StrategyType(recommendation.strategy_type),
        direction=Direction(recommendation.direction),
        expiry_date=recommendation.expiry_date,
        dte_at_entry=recommendation.dte,
        quantity=quantity,
        entry_time=execution_time,
        entry_price=execution_price,
        is_credit=recommendation.is_credit,
        conviction_entry=recommendation.conviction,
        advisor_component_entry=recommendation.advisor_component,
        sentiment_score_entry=recommendation.sentiment_score,
        macro_score_entry=recommendation.macro_score,
        status=PositionStatus.OPEN,
    )


def update_position(
    db: Session,
    position_id: int,
    current_price: Optional[Decimal] = None,
    pnl_pct: Optional[Decimal] = None,
    dte_current: Optional[int] = None,
    conviction_now: Optional[Decimal] = None,
    advisor_component_now: Optional[Decimal] = None,
    sentiment_score_now: Optional[Decimal] = None,
    macro_score_now: Optional[Decimal] = None,
    last_exit_action: Optional[ExitAction] = None,
    last_exit_reason: Optional[str] = None,
    last_exit_decided_at: Optional[datetime] = None,
    status: Optional[PositionStatus] = None,
    closed_time: Optional[datetime] = None,
    realized_pnl_pct: Optional[Decimal] = None,
    notes: Optional[str] = None
) -> Optional[Position]:
    """Update a position"""
    db_position = db.query(Position).filter(Position.id == position_id).first()
    if db_position:
        if current_price is not None:
            db_position.current_price = current_price
        if pnl_pct is not None:
            db_position.pnl_pct = pnl_pct
        if dte_current is not None:
            db_position.dte_current = dte_current
        if conviction_now is not None:
            db_position.conviction_now = conviction_now
        if advisor_component_now is not None:
            db_position.advisor_component_now = advisor_component_now
        if sentiment_score_now is not None:
            db_position.sentiment_score_now = sentiment_score_now
        if macro_score_now is not None:
            db_position.macro_score_now = macro_score_now
        if last_exit_action is not None:
            db_position.last_exit_action = last_exit_action.value
        if last_exit_reason is not None:
            db_position.last_exit_reason = last_exit_reason
        if last_exit_decided_at is not None:
            db_position.last_exit_decided_at = last_exit_decided_at
        if status is not None:
            db_position.status = status.value
        if closed_time is not None:
            db_position.closed_time = closed_time
        if realized_pnl_pct is not None:
            db_position.realized_pnl_pct = realized_pnl_pct
        if notes is not None:
            db_position.notes = notes

        db.commit()
        db.refresh(db_position)
    return db_position


def update_position_status(
    db: Session,
    position_id: int,
    status: Optional[str] = None,
    closed_time: Optional[datetime] = None,
    realized_pnl_pct: Optional[Decimal] = None,
    notes: Optional[str] = None
) -> Optional[Position]:
    """
    Convenience wrapper to update status-related fields using string inputs.
    """
    status_enum = PositionStatus(status) if status else None
    return update_position(
        db=db,
        position_id=position_id,
        status=status_enum,
        closed_time=closed_time,
        realized_pnl_pct=realized_pnl_pct,
        notes=notes
    )


def mark_position_as_executed(db: Session, recommendation_id: int) -> Optional[Position]:
    """Mark a recommendation as executed (create a position from it)"""
    # This would typically get the recommendation and create a position from it
    # For now, assume we're creating a position directly with a recommendation reference
    return db.query(Position).filter(Position.recommendation_id == recommendation_id).first()


def close_position(
    db: Session,
    position_id: int,
    realized_pnl_pct: Decimal,
    closed_time: Optional[datetime] = None,
    notes: Optional[str] = None
) -> Optional[Position]:
    """Close a position"""
    if closed_time is None:
        from datetime import datetime
        closed_time = datetime.utcnow()

    return update_position(
        db,
        position_id,
        status=PositionStatus.CLOSED,
        realized_pnl_pct=realized_pnl_pct,
        closed_time=closed_time,
        notes=notes
    )


def get_positions_for_symbol_and_status(db: Session, symbol_id: int, status: PositionStatus) -> List[Position]:
    """Get positions for a specific symbol and status"""
    return db.query(Position).filter(
        Position.symbol_id == symbol_id,
        Position.status == status.value
    ).all()


def get_positions_by_expiry_date(db: Session, expiry_date: date) -> List[Position]:
    """Get positions by expiry date"""
    return db.query(Position).filter(Position.expiry_date == expiry_date).all()


def get_positions_for_date_range(db: Session, start_date: date, end_date: date) -> List[Position]:
    """Get positions for a date range"""
    return db.query(Position).filter(
        Position.entry_time >= start_date,
        Position.entry_time <= end_date
    ).all()


def delete_position(db: Session, position_id: int) -> bool:
    """Delete a position"""
    db_position = db.query(Position).filter(Position.id == position_id).first()
    if db_position:
        db.delete(db_position)
        db.commit()
        return True
    return False


def get_positions_with_recent_exit_signals(db: Session, minutes_back: int = 30) -> List[Position]:
    """Get positions that have received exit signals in the last specified minutes"""
    from sqlalchemy import and_, func
    from datetime import timedelta

    cutoff_time = datetime.utcnow() - timedelta(minutes=minutes_back)

    return db.query(Position).filter(
        and_(
            Position.last_exit_decided_at is not None,
            Position.last_exit_decided_at >= cutoff_time
        )
    ).all()
