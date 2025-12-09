from typing import List, Optional, Iterable
from sqlalchemy.orm import Session
from app.db.models import Symbol
from app.utils.enums import SymbolType


def get_symbol(db: Session, symbol_id: int) -> Optional[Symbol]:
    """Get a symbol by ID"""
    return db.query(Symbol).filter(Symbol.id == symbol_id).first()


def get_symbol_by_ticker(db: Session, ticker: str) -> Optional[Symbol]:
    """Get a symbol by ticker"""
    return db.query(Symbol).filter(Symbol.ticker == ticker).first()


def get_symbols_by_ticker(
    db: Session,
    tickers: Iterable[str],  # type: ignore
    only_active: bool = True,
) -> List[Symbol]:
    """
    Get symbols by their tickers

    Args:
        db: Database session
        tickers: Single ticker string or iterable of ticker strings
        only_active: Whether to filter only active symbols (default True)

    Returns:
        List of Symbol objects matching the tickers
    """
    from typing import cast
    # Normalize tickers to list if it's a single string
    if isinstance(tickers, str):
        tickers = [tickers]

    query = db.query(Symbol).filter(Symbol.ticker.in_(list(tickers)))

    if only_active:
        query = query.filter(Symbol.is_active == True)

    return query.all()


def get_symbols(db: Session, skip: int = 0, limit: int = 100) -> List[Symbol]:
    """Get symbols with pagination"""
    return db.query(Symbol).offset(skip).limit(limit).all()


def create_symbol(db: Session, ticker: str, name: Optional[str] = None,
                 symbol_type: SymbolType = SymbolType.STOCK, is_active: bool = True) -> Symbol:
    """Create a new symbol"""
    db_symbol = Symbol(
        ticker=ticker,
        name=name,
        type=symbol_type.value,
        is_active=is_active
    )
    db.add(db_symbol)
    db.commit()
    db.refresh(db_symbol)
    return db_symbol


def update_symbol(db: Session, symbol_id: int, name: Optional[str] = None,
                  symbol_type: Optional[SymbolType] = None, is_active: Optional[bool] = None) -> Optional[Symbol]:
    """Update a symbol"""
    db_symbol = db.query(Symbol).filter(Symbol.id == symbol_id).first()
    if db_symbol:
        if name is not None:
            db_symbol.name = name
        if symbol_type is not None:
            db_symbol.type = symbol_type.value
        if is_active is not None:
            db_symbol.is_active = is_active

        db.commit()
        db.refresh(db_symbol)
    return db_symbol


def delete_symbol(db: Session, symbol_id: int) -> bool:
    """Delete a symbol"""
    db_symbol = db.query(Symbol).filter(Symbol.id == symbol_id).first()
    if db_symbol:
        db.delete(db_symbol)
        db.commit()
        return True
    return False


def get_active_symbols(db: Session) -> List[Symbol]:
    """Get all active symbols"""
    return db.query(Symbol).filter(Symbol.is_active == True).all()