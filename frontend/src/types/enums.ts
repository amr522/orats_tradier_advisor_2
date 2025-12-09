// src/types/enums.ts

export enum StrategyType {
  LONG_CALL = "LONG_CALL",
  LONG_PUT = "LONG_PUT",
  BULL_PUT_SPREAD = "BULL_PUT_SPREAD",
  BEAR_CALL_SPREAD = "BEAR_CALL_SPREAD"
}

export enum ExitAction {
  EXIT_NOW = "EXIT_NOW",
  HOLD = "HOLD",
  REDUCE_SIZE = "REDUCE_SIZE",
  AVERAGE_DOWN_ONCE = "AVERAGE_DOWN_ONCE"
}

export enum Direction {
  BULLISH = "bullish",
  BEARISH = "bearish",
  NEUTRAL = "neutral"
}

export enum PositionStatus {
  OPEN = "OPEN",
  PARTIALLY_CLOSED = "PARTIALLY_CLOSED",
  CLOSED = "CLOSED"
}

export enum SymbolType {
  INDEX = "INDEX",
  ETF = "ETF",
  LEVERAGED_ETF = "LEVERAGED_ETF",
  STOCK = "STOCK"
}