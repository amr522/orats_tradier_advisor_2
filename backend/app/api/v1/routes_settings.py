from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from datetime import datetime

from app.db.session import get_db
from app.db.models import Setting, Symbol
from app.db.crud.crud_settings import (
    get_all_settings, create_or_update_setting, get_setting_value, get_setting
)
from app.db.crud.crud_symbols import (
    get_symbols, create_symbol, get_symbol_by_ticker, update_symbol
)
from app.utils.enums import SymbolType

router = APIRouter()


# Pydantic models for API responses (matching the specification)
from pydantic import BaseModel
from typing import List as ListType


class SettingResponse(BaseModel):
    settings: Dict[str, Any]


class UpdateSettingsRequest(BaseModel):
    min_conviction: Optional[float]
    max_new_trades_per_day: Optional[int]
    max_positions_per_symbol: Optional[int]
    # Add other settings as needed


class SymbolResponse(BaseModel):
    id: int
    ticker: str
    name: Optional[str]
    type: str
    is_active: bool


class CreateSymbolRequest(BaseModel):
    ticker: str
    name: Optional[str]
    type: str
    is_active: bool = True


class SymbolsResponse(BaseModel):
    symbols: ListType[SymbolResponse]


@router.get("/settings", response_model=SettingResponse)
async def get_settings(
    db: Session = Depends(get_db)
):
    """
    Return current settings values.
    """
    settings_dict = get_all_settings(db)
    return SettingResponse(settings=settings_dict)


@router.post("/settings", response_model=SettingResponse)
async def update_settings(
    request: UpdateSettingsRequest,
    db: Session = Depends(get_db)
):
    """
    Update settings values (partial updates supported).
    """
    # Update each setting if provided in the request
    if request.min_conviction is not None:
        create_or_update_setting(db, "min_conviction", str(request.min_conviction), "Minimum conviction threshold")
    if request.max_new_trades_per_day is not None:
        create_or_update_setting(db, "max_new_trades_per_day", str(request.max_new_trades_per_day), "Maximum new trades per day")
    if request.max_positions_per_symbol is not None:
        create_or_update_setting(db, "max_positions_per_symbol", str(request.max_positions_per_symbol), "Maximum positions per symbol")

    # Return all settings
    settings_dict = get_all_settings(db)
    return SettingResponse(settings=settings_dict)


@router.get("/symbols", response_model=SymbolsResponse)
async def get_symbols_endpoint(
    db: Session = Depends(get_db)
):
    """
    Return current universe of symbols.
    """
    symbols = get_symbols(db)

    api_symbols = []
    for sym in symbols:
        api_sym = SymbolResponse(
            id=sym.id,
            ticker=sym.ticker,
            name=sym.name,
            type=sym.type,
            is_active=sym.is_active
        )
        api_symbols.append(api_sym)

    return SymbolsResponse(symbols=api_symbols)


@router.post("/symbols", response_model=SymbolResponse)
async def create_or_update_symbol(
    request: CreateSymbolRequest,
    db: Session = Depends(get_db)
):
    """
    Add or update a symbol in the universe.
    """
    # Validate symbol type
    try:
        symbol_type = SymbolType(request.type)
    except ValueError:
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail="Invalid symbol type")

    # Check if symbol already exists
    existing_symbol = get_symbol_by_ticker(db, request.ticker)
    if existing_symbol:
        # Update existing symbol
        updated_symbol = update_symbol(
            db=db,
            symbol_id=existing_symbol.id,
            name=request.name,
            symbol_type=symbol_type,
            is_active=request.is_active
        )
        if not updated_symbol:
            from fastapi import HTTPException
            raise HTTPException(status_code=500, detail="Failed to update symbol")
        symbol = updated_symbol
    else:
        # Create new symbol
        symbol = create_symbol(
            db=db,
            ticker=request.ticker,
            name=request.name,
            symbol_type=symbol_type,
            is_active=request.is_active
        )

    # Convert to API format
    api_sym = SymbolResponse(
        id=symbol.id,
        ticker=symbol.ticker,
        name=symbol.name,
        type=symbol.type,
        is_active=symbol.is_active
    )

    return api_sym
