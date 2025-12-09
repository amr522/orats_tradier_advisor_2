from typing import Dict, List, Optional, Union, Any, Tuple, Protocol, Callable
from decimal import Decimal
from datetime import datetime
from app.utils.enums import StrategyType, ExitAction


# Basic type aliases
Percentage = Decimal  # Value between 0 and 100
Price = Decimal
Amount = Decimal
Quantity = int
DTE = int  # Days to expiration
Probability = Decimal  # Value between 0 and 1


# Financial metric types
class PriceData(Protocol):
    open: Price
    high: Price
    low: Price
    close: Price
    volume: int
    date: datetime


# Complex data structures
SymbolData = Dict[str, Any]
FeatureBundle = Dict[str, Any]
ORATSData = Dict[str, Any]
TradierData = Dict[str, Any]
FREDData = Dict[str, Any]


# Trading-related types
class TradeSignal:
    def __init__(
        self,
        symbol: str,
        strategy_type: StrategyType,
        direction: str,
        entry_price: Price,
        stop_loss: Optional[Price] = None,
        target_price: Optional[Price] = None,
        conviction: Percentage = Decimal('0'),
        dte: Optional[DTE] = None,
        expiration_date: Optional[datetime] = None,
        notes: Optional[str] = None
    ):
        self.symbol = symbol
        self.strategy_type = strategy_type
        self.direction = direction
        self.entry_price = entry_price
        self.stop_loss = stop_loss
        self.target_price = target_price
        self.conviction = conviction
        self.dte = dte
        self.expiration_date = expiration_date
        self.notes = notes


class PositionMetrics:
    def __init__(
        self,
        entry_price: Price,
        current_price: Price,
        quantity: Quantity,
        is_credit: bool = True,
        entry_time: Optional[datetime] = None,
        current_time: Optional[datetime] = None
    ):
        self.entry_price = entry_price
        self.current_price = current_price
        self.quantity = quantity
        self.is_credit = is_credit
        self.entry_time = entry_time or datetime.utcnow()
        self.current_time = current_time or datetime.utcnow()


# Callback function types
OnTradeSignal = Callable[[TradeSignal], None]
OnError = Callable[[Exception], None]
OnExitAction = Callable[[ExitAction], None]


# Event types
EventCallback = Callable[..., None]
EventHandler = Dict[str, List[EventCallback]]