from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from datetime import datetime, date
from decimal import Decimal

from app.db.session import get_db
from app.db.models import Scan, Recommendation, Symbol
from app.db.crud.crud_scans import get_scan, get_scans, get_most_recent_successful_scan
from app.db.crud.crud_recommendations import get_recommendations_by_scan, get_top_recommendations
from app.db.crud.crud_symbols import get_symbols
from app.utils.enums import StrategyType, PositionStatus, ExitAction
from app.domain.features_structs import SymbolFeatureBundle
from app.domain.advisor import CandidateTrade

router = APIRouter()


# Pydantic models for API responses (matching the specification)
from pydantic import BaseModel
from typing import List as ListType


class ApiScan(BaseModel):
    id: int
    started_at: datetime
    completed_at: Optional[datetime]
    status: str
    market_session_tag: str
    notes: Optional[str]


class ApiTrade(BaseModel):
    id: int
    symbol: str
    symbol_type: str
    strategy_type: str
    direction: str
    expiry_date: date
    dte: int
    short_strike: Optional[Decimal]
    long_strike: Optional[Decimal]
    option_side: Optional[str]
    entry_debit_credit: Decimal
    is_credit: bool
    max_profit: Decimal
    max_loss: Decimal
    breakeven_price: Optional[Decimal]
    est_pop: Optional[Decimal]
    margin_required: Optional[Decimal]
    advisor_component: Decimal
    sentiment_score: Decimal
    macro_score: Decimal
    conviction: Decimal
    flags: ListType[str]
    explanation_short: Optional[str]
    created_at: datetime


class AdvisorResponse(BaseModel):
    scan: Optional[ApiScan]
    trades: ListType[ApiTrade]


@router.get("/advisor/trades", response_model=AdvisorResponse)
async def get_advisor_trades(
    symbol: Optional[str] = Query(None, description="Filter by ticker"),
    min_conviction: Optional[float] = Query(None, description="Override minimum conviction"),
    limit: Optional[int] = Query(5, ge=1, le=20, description="Max number of trades to return"),
    db: Session = Depends(get_db)
):
    """
    Return current top trade recommendations for the most recent successful scan.
    """
    from app.domain.services.service_advisor import AdvisorService

    # Use the service to handle the business logic
    advisor_service = AdvisorService(db)

    # Get recommendations from the advisor service
    scan, recommendations = await advisor_service.get_current_recommendations(
        symbol=symbol,
        min_conviction=min_conviction,
        limit=limit
    )

    return AdvisorResponse(scan=scan, trades=recommendations)


@router.get("/advisor/trades/{scan_id}", response_model=AdvisorResponse)
async def get_advisor_trades_by_scan_id(
    scan_id: int,
    db: Session = Depends(get_db)
):
    """
    Return recommendations for a specific past scan.
    """
    scan = get_scan(db, scan_id)
    if not scan:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Scan not found")

    recommendations = get_recommendations_by_scan(db, scan_id)

    # Convert to API format
    api_recs = []
    for rec in recommendations:
        api_rec = ApiTrade(
            id=rec.id,
            symbol=rec.symbol.ticker,
            symbol_type=rec.symbol.type,
            strategy_type=rec.strategy_type,
            direction=rec.direction,
            expiry_date=rec.expiry_date,
            dte=rec.dte,
            short_strike=rec.short_strike,
            long_strike=rec.long_strike,
            option_side=rec.option_side,
            entry_debit_credit=rec.entry_debit_credit,
            is_credit=rec.is_credit,
            max_profit=rec.max_profit,
            max_loss=rec.max_loss,
            breakeven_price=rec.breakeven_price,
            est_pop=rec.est_pop,
            margin_required=rec.margin_required,
            advisor_component=rec.advisor_component,
            sentiment_score=rec.sentiment_score,
            macro_score=rec.macro_score,
            conviction=rec.conviction,
            flags=rec.flags or [],
            explanation_short=rec.explanation_short,
            created_at=rec.created_at
        )
        api_recs.append(api_rec)

    api_scan = ApiScan(
        id=scan.id,
        started_at=scan.started_at,
        completed_at=scan.completed_at,
        status=scan.status,
        market_session_tag=scan.market_session_tag,
        notes=scan.notes
    )

    return AdvisorResponse(scan=api_scan, trades=api_recs)
