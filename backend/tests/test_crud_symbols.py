import pytest
import tempfile
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.db.models import Base, Symbol
from app.utils.enums import SymbolType
from app.db.crud.crud_symbols import get_symbols_by_ticker


@pytest.fixture
def db_session():
    # Create a temporary in-memory SQLite database for testing
    engine = create_engine("sqlite:///:memory:")

    # Create only the Symbol table, not all tables with JSONB columns
    Base.metadata.tables['symbols'].create(bind=engine)

    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()

    # Add test symbols to the database
    test_symbols = [
        Symbol(ticker="SPY", name="SPDR S&P 500 ETF", type=SymbolType.ETF.value, is_active=True),
        Symbol(ticker="QQQ", name="Invesco QQQ Trust", type=SymbolType.ETF.value, is_active=True),
        Symbol(ticker="TQQQ", name="ProShares UltraPro QQQ", type=SymbolType.LEVERAGED_ETF.value, is_active=False),
        Symbol(ticker="AAPL", name="Apple Inc.", type=SymbolType.STOCK.value, is_active=True)
    ]

    for symbol in test_symbols:
        session.add(symbol)
    session.commit()

    yield session
    session.close()


def test_get_symbols_by_ticker_single(db_session):
    """Test getting symbols by single ticker"""
    result = get_symbols_by_ticker(db_session, "SPY")
    assert len(result) == 1
    assert result[0].ticker == "SPY"


def test_get_symbols_by_ticker_multiple(db_session):
    """Test getting symbols by multiple tickers"""
    tickers = ["SPY", "QQQ", "AAPL"]
    result = get_symbols_by_ticker(db_session, tickers)
    assert len(result) == 3
    
    returned_tickers = [symbol.ticker for symbol in result]
    for ticker in tickers:
        assert ticker in returned_tickers


def test_get_symbols_by_ticker_only_active(db_session):
    """Test that only_active parameter works"""
    tickers = ["SPY", "TQQQ"]  # TQQQ is inactive

    # only_active=True (default) - should return only SPY (since TQQQ is inactive)
    result_active = get_symbols_by_ticker(db_session, tickers, only_active=True)
    assert len(result_active) == 1  # Only SPY from the requested tickers is active
    assert result_active[0].ticker == "SPY"

    # Also test with tickers that include an active one
    tickers2 = ["SPY", "AAPL"]  # Both are active
    result_active2 = get_symbols_by_ticker(db_session, tickers2, only_active=True)
    assert len(result_active2) == 2  # Both SPY and AAPL are active
    tickers_returned = set([s.ticker for s in result_active2])
    assert "SPY" in tickers_returned
    assert "AAPL" in tickers_returned


def test_get_symbols_by_ticker_include_inactive(db_session):
    """Test getting symbols including inactive ones"""
    tickers = ["SPY", "TQQQ"]  # TQQQ is inactive
    
    # only_active=False - should return both SPY and TQQQ
    result_all = get_symbols_by_ticker(db_session, tickers, only_active=False)
    assert len(result_all) == 2
    
    returned_tickers = set([symbol.ticker for symbol in result_all])
    assert "SPY" in returned_tickers
    assert "TQQQ" in returned_tickers


if __name__ == "__main__":
    pytest.main([__file__])