// src/types/types.ts
import { StrategyType, Direction, ExitAction } from './enums';

export interface Scan {
  id: number;
  started_at: string; // ISO 8601 datetime string
  completed_at: string | null;
  status: string; // SUCCESS, FAILED, PARTIAL
  market_session_tag: string; // REGULAR, PRE, POST, CLOSED
  notes: string | null;
}

export interface Trade {
  id: number;
  symbol: string;
  symbol_type: string; // INDEX, ETF, LEVERAGED_ETF, STOCK
  strategy_type: StrategyType;
  direction: Direction;
  expiry_date: string;
  dte: number;
  short_strike: number | null;
  long_strike: number | null;
  option_side: string | null; // call, put for long options
  entry_debit_credit: number;
  is_credit: boolean; // true for credit spreads, false for debits/longs
  max_profit: number;
  max_loss: number;
  breakeven_price: number | null;
  est_pop: number | null; // probability of profit (0-1)
  margin_required: number | null;
  advisor_component: number;
  sentiment_score: number;
  macro_score: number;
  conviction: number; // 0-100
  flags: string[]; // [conflict_news_vs_quant, leveraged_etf, don_t_chase_filtered, etc.]
  explanation_short: string | null;
  created_at: string;
}

export interface Position {
  id: number;
  symbol: string;
  strategy_type: StrategyType;
  direction: Direction;
  expiry_date: string;
  dte_at_entry: number;
  dte_current: number | null;
  quantity: number;
  entry_time: string;
  entry_price: number;
  is_credit: boolean;
  current_price: number | null;
  pnl_pct: number | null;
  conviction_entry: number;
  advisor_component_entry: number;
  sentiment_score_entry: number;
  macro_score_entry: number;
  conviction_now: number | null;
  advisor_component_now: number | null;
  sentiment_score_now: number | null;
  macro_score_now: number | null;
  last_exit_action: ExitAction | null;
  last_exit_reason: string | null;
  last_exit_decided_at: string | null;
  status: string; // OPEN, PARTIALLY_CLOSED, CLOSED
  closed_time: string | null;
  realized_pnl_pct: number | null;
  notes: string | null;
}

export interface ScanStatus {
  scan_enabled: boolean;
  panic_mode: boolean;
  last_scan: Scan | null;
  last_sentiment_refresh: string | null;
  market_open: boolean;
}

export interface Symbol {
  id: number;
  ticker: string;
  name: string | null;
  type: string; // INDEX, ETF, LEVERAGED_ETF, STOCK
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface Setting {
  key: string;
  value: string;
}

export interface Log {
  id: number;
  level: string; // INFO, WARNING, ERROR
  source: string; // orats_client, tradier_client, llm_client, advisor, etc.
  message: string;
  details: any | null; // structured context
  created_at: string; // ISO 8601 datetime string
}