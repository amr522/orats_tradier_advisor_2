from datetime import date, datetime
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from typing import Optional, List
from decimal import Decimal
from fastapi.responses import Response, JSONResponse

from app.db.session import get_db
from app.db.models import Recommendation, Scan, Symbol
from app.db.crud.crud_recommendations import (
    get_recommendations_by_date_range,
    get_recommendations_by_scan
)
from app.utils.enums import SymbolType, StrategyType, Direction


router = APIRouter()


@router.get("/recommendations/today")
async def export_today_recommendations(
    format: str = Query("json", description="Format: 'json' or 'csv'"),
    db: Session = Depends(get_db)
):
    """
    Export today's recommendations (for user's analysis).
    """
    from datetime import datetime
    today = datetime.utcnow().date()

    # Get all recommendations for today
    recommendations = get_recommendations_by_date_range(
        db=db,
        start_date=today,
        end_date=today
    )

    # Convert to export format
    export_data = []
    for rec in recommendations:
        rec_data = {
            "id": rec.id,
            "symbol": rec.symbol.ticker,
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
        export_data.append(rec_data)

    # Return in requested format
    if format.lower() == "csv":
        # In a real implementation, we'd generate CSV
        # For now, returning JSON with proper content-type header
        import json
        import io
        import csv
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=export_data[0].keys() if export_data else [])
        writer.writeheader()
        writer.writerows(export_data)
        csv_content = output.getvalue()
        output.close()
        
        return Response(
            content=csv_content,
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename=recommendations_{today.strftime('%Y%m%d')}.csv"}
        )
    else:  # JSON format
        return JSONResponse(
            content={"date": today.isoformat(), "recommendations": export_data},
            media_type="application/json",
            headers={"Content-Disposition": f"attachment; filename=recommendations_{today.strftime('%Y%m%d')}.json"}
        )


@router.get("/history")
async def export_history(
    start_date: Optional[date] = Query(None, description="Start date (inclusive)"),
    end_date: Optional[date] = Query(None, description="End date (inclusive)"),
    symbol: Optional[str] = Query(None, description="Symbol filter (optional)"),
    format: str = Query("csv", description="Format: 'json' or 'csv'"),
    db: Session = Depends(get_db)
):
    """
    Export historical recommendations + execution info.
    """
    from datetime import datetime

    if not start_date:
        start_date = datetime.utcnow().date().replace(day=1)  # Default to start of current month
    if not end_date:
        end_date = datetime.utcnow().date()  # Default to today

    # Get recommendations for date range
    from app.db.crud.crud_recommendations import get_recommendations_for_date_range
    recommendations = get_recommendations_for_date_range(
        db=db,
        start_date=start_date,
        end_date=end_date
    )

    # Apply symbol filter if provided
    if symbol:
        recommendations = [rec for rec in recommendations if rec.symbol.ticker == symbol]

    # Convert to export format
    export_rows = []
    for rec in recommendations:
        row = {
            "recommendation_id": rec.id,
            "symbol": rec.symbol.ticker,
            "symbol_type": rec.symbol.type,
            "strategy_type": rec.strategy_type,
            "direction": rec.direction,
            "expiry_date": rec.expiry_date.isoformat(),
            "dte": rec.dte,
            "advisor_component": float(rec.advisor_component),
            "sentiment_score": float(rec.sentiment_score),
            "macro_score": float(rec.macro_score),
            "conviction": float(rec.conviction),
            "max_profit": float(rec.max_profit),
            "max_loss": float(rec.max_loss),
            "est_pop": float(rec.est_pop) if rec.est_pop else None,
            "executed": rec.position is not None,  # Check if this recommendation resulted in a position
            "position_id": rec.position.id if rec.position else None,
            "created_at": rec.created_at.isoformat()
        }

        export_rows.append(row)

    # Return in requested format
    if format.lower() == "json":
        return JSONResponse(
            content={"rows": export_rows},
            media_type="application/json",
            headers={"Content-Disposition": f"attachment; filename=history_{start_date.strftime('%Y%m%d')}_{end_date.strftime('%Y%m%d')}.json"}
        )
    else:  # CSV format
        import io
        import csv
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=export_rows[0].keys() if export_rows else [])
        writer.writeheader()
        writer.writerows(export_rows)
        csv_content = output.getvalue()
        output.close()
        
        return Response(
            content=csv_content,
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename=history_{start_date.strftime('%Y%m%d')}_{end_date.strftime('%Y%m%d')}.csv"}
        )
