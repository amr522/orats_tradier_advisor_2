from typing import List, Optional
from datetime import datetime, date
from decimal import Decimal
from sqlalchemy.orm import Session
from app.db.models import Recommendation, Symbol
from app.utils.enums import StrategyType, Direction


def get_recommendation(db: Session, recommendation_id: int) -> Optional[Recommendation]:
    """Get a recommendation by ID"""
    return db.query(Recommendation).filter(Recommendation.id == recommendation_id).first()


def get_recommendation_by_scan_and_symbol(db: Session, scan_id: int, symbol_id: int) -> Optional[Recommendation]:
    """Get a recommendation by scan and symbol"""
    return db.query(Recommendation).filter(
        Recommendation.scan_id == scan_id,
        Recommendation.symbol_id == symbol_id
    ).first()


def get_recommendations_by_scan(db: Session, scan_id: int) -> List[Recommendation]:
    """Get all recommendations for a specific scan"""
    return db.query(Recommendation).filter(Recommendation.scan_id == scan_id).all()


def get_recommendations_by_symbol(db: Session, symbol_id: int, skip: int = 0, limit: int = 100) -> List[Recommendation]:
    """Get recommendations for a specific symbol with pagination"""
    return db.query(Recommendation).filter(
        Recommendation.symbol_id == symbol_id
    ).order_by(Recommendation.created_at.desc()).offset(skip).limit(limit).all()


def get_recommendations(db: Session, skip: int = 0, limit: int = 100) -> List[Recommendation]:
    """Get recommendations with pagination"""
    return db.query(Recommendation).order_by(Recommendation.created_at.desc()).offset(skip).limit(limit).all()


def get_recommendations_by_conviction(db: Session, min_conviction: float, skip: int = 0, limit: int = 100) -> List[Recommendation]:
    """Get recommendations with conviction above a threshold"""
    return db.query(Recommendation).filter(
        Recommendation.conviction >= min_conviction
    ).order_by(Recommendation.conviction.desc()).offset(skip).limit(limit).all()


def get_recommendations_for_expiry_date(db: Session, expiry_date: date) -> List[Recommendation]:
    """Get recommendations for a specific expiry date"""
    return db.query(Recommendation).filter(Recommendation.expiry_date == expiry_date).all()


def create_recommendation(
    db: Session,
    scan_id: int,
    symbol_id: int,
    strategy_type: StrategyType,
    direction: Direction,
    expiry_date: date,
    dte: int,
    entry_debit_credit: Decimal,
    is_credit: bool,
    max_profit: Decimal,
    max_loss: Decimal,
    advisor_component: Decimal,
    sentiment_score: Decimal,
    macro_score: Decimal,
    conviction: Decimal,
    short_strike: Optional[Decimal] = None,
    long_strike: Optional[Decimal] = None,
    option_side: Optional[str] = None,
    breakeven_price: Optional[Decimal] = None,
    est_pop: Optional[Decimal] = None,
    margin_required: Optional[Decimal] = None,
    flags: Optional[list] = None,
    explanation_short: Optional[str] = None,
    explanation_details: Optional[dict] = None
) -> Recommendation:
    """Create a new recommendation"""
    db_recommendation = Recommendation(
        scan_id=scan_id,
        symbol_id=symbol_id,
        strategy_type=strategy_type.value,
        direction=direction.value,
        expiry_date=expiry_date,
        dte=dte,
        short_strike=short_strike,
        long_strike=long_strike,
        option_side=option_side,
        entry_debit_credit=entry_debit_credit,
        is_credit=is_credit,
        max_profit=max_profit,
        max_loss=max_loss,
        breakeven_price=breakeven_price,
        est_pop=est_pop,
        margin_required=margin_required,
        advisor_component=advisor_component,
        sentiment_score=sentiment_score,
        macro_score=macro_score,
        conviction=conviction,
        flags=flags,
        explanation_short=explanation_short,
        explanation_details=explanation_details
    )
    db.add(db_recommendation)
    db.commit()
    db.refresh(db_recommendation)
    return db_recommendation


def update_recommendation(
    db: Session,
    recommendation_id: int,
    conviction: Optional[Decimal] = None,
    advisor_component: Optional[Decimal] = None,
    sentiment_score: Optional[Decimal] = None,
    macro_score: Optional[Decimal] = None,
    flags: Optional[list] = None,
    explanation_short: Optional[str] = None,
    explanation_details: Optional[dict] = None
) -> Optional[Recommendation]:
    """Update a recommendation"""
    db_recommendation = db.query(Recommendation).filter(Recommendation.id == recommendation_id).first()
    if db_recommendation:
        if conviction is not None:
            db_recommendation.conviction = conviction
        if advisor_component is not None:
            db_recommendation.advisor_component = advisor_component
        if sentiment_score is not None:
            db_recommendation.sentiment_score = sentiment_score
        if macro_score is not None:
            db_recommendation.macro_score = macro_score
        if flags is not None:
            db_recommendation.flags = flags
        if explanation_short is not None:
            db_recommendation.explanation_short = explanation_short
        if explanation_details is not None:
            db_recommendation.explanation_details = explanation_details

        db.commit()
        db.refresh(db_recommendation)
    return db_recommendation


def get_top_recommendations(db: Session, limit: int = 5) -> List[Recommendation]:
    """Get top recommendations by conviction"""
    return db.query(Recommendation).order_by(Recommendation.conviction.desc()).limit(limit).all()


def get_recommendations_by_date_range(
    db: Session,
    start_date: date,
    end_date: date,
    symbol: Optional[str] = None
) -> List[Recommendation]:
    """
    Get recommendations by date range with optional symbol filter
    """
    query = db.query(Recommendation).join(Recommendation.symbol)

    # Convert dates to datetime for proper filtering
    from datetime import datetime
    start_datetime = datetime.combine(start_date, datetime.min.time())
    end_datetime = datetime.combine(end_date, datetime.max.time())

    # Apply date filters
    query = query.filter(Recommendation.created_at.between(start_datetime, end_datetime))

    # Apply symbol filter if provided
    if symbol:
        query = query.filter(Symbol.ticker == symbol)

    return query.all()


def get_recommendations_for_date_range(db: Session, start_date: date, end_date: date) -> List[Recommendation]:
    """Get recommendations for a date range"""
    from datetime import datetime
    start_datetime = datetime.combine(start_date, datetime.min.time())
    end_datetime = datetime.combine(end_date, datetime.max.time())

    return db.query(Recommendation).filter(
        Recommendation.created_at >= start_datetime,
        Recommendation.created_at <= end_datetime
    ).all()


def delete_recommendation(db: Session, recommendation_id: int) -> bool:
    """Delete a recommendation"""
    db_recommendation = db.query(Recommendation).filter(Recommendation.id == recommendation_id).first()
    if db_recommendation:
        db.delete(db_recommendation)
        db.commit()
        return True
    return False


def get_executable_recommendations(db: Session) -> List[Recommendation]:
    """Get recommendations that are ready for execution (high conviction)"""
    min_conviction = 70  # This could come from settings
    return db.query(Recommendation).filter(
        Recommendation.conviction >= min_conviction
    ).order_by(Recommendation.conviction.desc()).all()
