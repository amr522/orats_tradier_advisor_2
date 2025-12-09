from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session
from typing import Optional, Any
from pydantic import BaseModel
from typing import List as ListType

from app.db.session import get_db
from app.api import deps
from app.db.crud.crud_scans import get_scan
from app.db.crud.crud_recommendations import get_recommendations_by_scan
from app.domain.services.service_advisor import AdvisorService


router = APIRouter()


class ApiScan(BaseModel):
    id: int
    started_at: str
    completed_at: Optional[str]
    status: str
    market_session_tag: str
    notes: Optional[str]


class ApiTrade(BaseModel):
    id: int
    symbol: str
    symbol_type: str
    strategy_type: str
    direction: str
    expiry_date: str
    dte: int
    short_strike: Optional[float]
    long_strike: Optional[float]
    option_side: Optional[str]
    entry_debit_credit: float
    is_credit: bool
    max_profit: float
    max_loss: float
    breakeven_price: Optional[float]
    est_pop: Optional[float]
    margin_required: Optional[float]
    advisor_component: float
    sentiment_score: float
    macro_score: float
    conviction: float
    flags: ListType[str]
    explanation_short: Optional[str]
    created_at: str


class AdvisorResponse(BaseModel):
    scan: Optional[ApiScan]
    trades: ListType[ApiTrade]
    data_freshness: Optional[str] = None
    data_timestamp: Optional[str] = None


@router.get("/trades", response_model=AdvisorResponse)
async def get_advisor_trades(
    symbol: Optional[str] = Query(None, description="Filter by ticker"),
    min_conviction: Optional[float] = Query(None, description="Override minimum conviction"),
    limit: Optional[int] = Query(5, ge=1, le=20, description="Max trades to return"),
    advisor_service: AdvisorService = Depends(deps.get_advisor_service)
):
    """
    Return current top trade recommendations for most recent successful scan.
    """
    return await advisor_service.get_current_trades(
        symbol=symbol, min_conviction=min_conviction, limit=limit
    )


@router.get("/trades/{scan_id}", response_model=AdvisorResponse)
async def get_advisor_trades_by_scan_id(
    scan_id: int,
    db: Session = Depends(get_db)
):
    """
    Return recommendations for a specific past scan.
    """
    scan = get_scan(db, scan_id)
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")
    
    # Get recommendations for this scan
    recommendations = get_recommendations_by_scan(db, scan_id=scan_id)
    
    # Convert to API response format
    trades = []
    for rec in recommendations:
        trade = {
            "id": rec.id,
            "symbol": rec.symbol.ticker,
            "symbol_type": rec.symbol.type,
            "strategy_type": rec.strategy_type,
            "direction": rec.direction,
            "expiry_date": rec.expiry_date.isoformat(),
            "dte": rec.dte,
            "short_strike": float(rec.short_strike) if rec.short_strike else None,
            "long_strike": float(rec.long_strike) if rec.long_strike else None,
            "option_side": rec.option_side,
            "entry_debit_credit": float(rec.entry_debit_credit),
            "is_credit": rec.is_credit,
            "max_profit": float(rec.max_profit),
            "max_loss": float(rec.max_loss),
            "breakeven_price": float(rec.breakeven_price) if rec.breakeven_price else None,
            "est_pop": float(rec.est_pop) if rec.est_pop else None,
            "margin_required": float(rec.margin_required) if rec.margin_required else None,
            "advisor_component": float(rec.advisor_component),
            "sentiment_score": float(rec.sentiment_score),
            "macro_score": float(rec.macro_score),
            "conviction": float(rec.conviction),
            "flags": rec.flags or [],
            "explanation_short": rec.explanation_short,
            "created_at": rec.created_at.isoformat()
        }
        trades.append(trade)
    
    scan_info = {
        "id": scan.id,
        "started_at": scan.started_at.isoformat(),
        "completed_at": scan.completed_at.isoformat() if scan.completed_at else None,
        "status": scan.status,
        "market_session_tag": scan.market_session_tag,
        "notes": scan.notes
    }
    
    return {
        "scan": scan_info,
        "trades": trades,
        "data_freshness": "historical",
        "data_timestamp": scan.completed_at.isoformat() if scan.completed_at else scan.started_at.isoformat()
    }


@router.get("/debug", response_model=Any)
async def advisor_debug(
    symbols: Optional[str] = Query(None, description="Comma-separated tickers; defaults to active watchlist"),
    max_trades: int = Query(5, ge=1, le=20),
    db: Session = Depends(get_db),
    advisor_service: AdvisorService = Depends(deps.get_advisor_service)
):
    """
    Run a non-persistent advisor scan and return diagnostics.
    """
    symbol_list = None
    if symbols:
        symbol_list = [s.strip().upper() for s in symbols.split(",") if s.strip()]

    return await advisor_service.run_debug_scan(db_session=db, symbols=symbol_list, max_trades=max_trades)
