from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime

from app.db.session import get_db
from app.db.models import Symbol, Setting
from app.db.crud.crud_symbols import (
    get_symbol, get_symbols, create_symbol, update_symbol, delete_symbol, get_symbol_by_ticker
)
from app.db.crud.crud_settings import get_all_settings, create_or_update_setting
from app.utils.enums import SymbolType


router = APIRouter()


@router.get("/")
async def get_settings(
    db: Session = Depends(get_db)
):
    """
    Return current settings values.
    """
    settings_dict = get_all_settings(db)
    
    return {"settings": settings_dict}


@router.post("/")
async def update_settings(
    settings_updates: dict,
    db: Session = Depends(get_db)
):
    """
    Update settings values (partial updates supported).
    """
    # Update each setting in the request
    for key, value in settings_updates.items():
        create_or_update_setting(
            db=db,
            key=key,
            value=str(value),
            description=f"Updated via API at {datetime.utcnow()}"
        )
    
    # Return all settings after update
    updated_settings = get_all_settings(db)
    return {"settings": updated_settings}


@router.get("/symbols")
async def get_symbols_list(
    db: Session = Depends(get_db)
):
    """
    Return current universe of symbols.
    """
    symbols = get_symbols(db)
    
    symbol_list = []
    for sym in symbols:
        symbol_data = {
            "id": sym.id,
            "ticker": sym.ticker,
            "name": sym.name,
            "type": sym.type,
            "is_active": sym.is_active,
            "created_at": sym.created_at.isoformat(),
            "updated_at": sym.updated_at.isoformat()
        }
        symbol_list.append(symbol_data)
    
    return {"symbols": symbol_list}


@router.post("/symbols")
async def create_or_update_symbol_endpoint(
    ticker: str,
    name: Optional[str] = None,
    type: str = "STOCK",  # Default to STOCK
    is_active: bool = True,
    db: Session = Depends(get_db)
):
    """
    Add or update a symbol in the universe.
    """
    # Check if symbol already exists
    existing_symbol = get_symbol_by_ticker(db, ticker)
    
    if existing_symbol:
        # Update the existing symbol
        updated_symbol = update_symbol(
            db=db,
            symbol_id=existing_symbol.id,
            name=name,
            type=type,
            is_active=is_active
        )
        symbol = updated_symbol
    else:
        # Create a new symbol
        symbol = create_symbol(
            db=db,
            ticker=ticker,
            name=name,
            type=type,
            is_active=is_active
        )
    
    # Return the symbol in API format
    return {
        "id": symbol.id,
        "ticker": symbol.ticker,
        "name": symbol.name,
        "type": symbol.type,
        "is_active": symbol.is_active,
        "created_at": symbol.created_at.isoformat(),
        "updated_at": symbol.updated_at.isoformat()
    }
