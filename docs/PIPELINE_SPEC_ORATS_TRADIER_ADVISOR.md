# Pipeline Specification – orats-tradier-advisor

> This file defines the **exact workflows and data flows** for the system.
> Any AI assistant must follow these steps precisely and not change the logic unless explicitly requested.

---

## 0. Overview of Pipelines

The system has these coordinated pipelines:

1. **Market Scan Pipeline** (every 15 min during market hours)
2. **Sentiment Pipeline** (hourly + events)
3. **Macro Pipeline** (daily)
4. **Advisor Pipeline** (per symbol per scan)
5. **Exit Pipeline** (per position, periodic)
6. **Gap Check Pipeline** (at market open)
7. **LLM Orchestration Pipeline**

Each section defines: **Trigger** → **Inputs** → **Steps** → **Outputs** → **Rules**.

---

## 1. Market Scan Pipeline (Every 15 Minutes)

### 1.1 Trigger

- Scheduler triggers **every 15 minutes** during US market hours **if**:
  - `scan_enabled = True` in settings
  - `panic_mode = False` 
  - Market is open (per market_hours.is_market_open())

### 1.2 Inputs

- Symbol universe from DB:
  - `SPY`, `QQQ`
  - `TQQQ`, `SQQQ`, `SPXL` (credit spreads only)
  - Configured liquid stocks (5–10 names, e.g. AAPL, MSFT, TSLA)
- Latest **ORATS data** for each symbol:
  - Cores data
  - Summaries/Monies data  
  - Strikes data
- Latest **price history** for each symbol (for TA calculations)
- Latest **MacroSnapshot** (from FRED, cached daily)
- Latest **SentimentSnapshots** for each symbol:
  - If sentiment is stale or missing → mark `sentiment_ok = False` for that symbol

### 1.3 Steps – Per Symbol

For each symbol in the universe:

1. **Build TA Outputs** (using `features_ta.py`):
   - Compute ADX(14), ATR(20), basic regime ("trend" vs "chop" vs "overextended"), etc.
   - Output: `TAOutputs` with indicators.

2. **Build SymbolFeatureBundle** (using `features_orats.py`):
   - Combine:
     - `OratsCoreSnapshot` (parsed ORATS Cores)
     - `TAOutputs` (technical indicators)
     - `OratsSummarySnapshot` (for skew, earnings)
     - `OratsStrikeRows` (for greeks, pricing)
     - `MacroSnapshot` (from DB)
   - Compute `advisor_component` (0–100, from ORATS + TA only)
   - Output: `SymbolFeatureBundle` with all features and `advisor_component`.

3. **Fetch current SentimentSnapshot** for symbol from DB:
   - If not available or too stale (older than 1 hour) → mark `sentiment_ok = False` for this symbol.
   - Use the `sentiment_score` and `tone_tag` from this snapshot.

4. **Determine direction** (in `advisor.py`):
   - Combine `feature_bundle.trend.trend_regime_tag`, `sentiment_score`, `macro.risk_on_off_score`.
   - Output: `"bullish" | "bearish" | "neutral"`.
   - If `"neutral"` → no trades for this symbol this scan.

5. **Select instrument type** (in `advisor.py`):
   - If symbol is leveraged ETF (`TQQQ`, `SQQQ`, `SPXL`):
     - If direction `"bullish"` → `BULL_PUT_SPREAD`
     - If direction `"bearish"` → `BEAR_CALL_SPREAD`
     - If direction `"neutral"` → skip
   - Else (normal symbols):
     - If `vol_regime_tag == "cheap"` AND `trend_regime_tag == "bull"`/`"bear"`:
       - Prefer **long options**:
         - Long calls for bullish
         - Long puts for bearish
     - If `vol_regime_tag == "expensive"` OR `trend_regime_tag == "chop"`:
       - Prefer **credit spreads**:
         - Bull put spreads for bullish
         - Bear call spreads for bearish
     - If `vol_regime_tag == "normal"`:
       - Default to spreads (safer approach)
   - If no valid instrument type → skip this symbol.

6. **Apply "don't chase" logic** (in `advisor.py`):
   - From `TAOutputs` and current price:
     - Compute distance from recent swing points in ATR units
   - If price is **> ~2 ATR** beyond last pullback in trade direction AND conviction is marginal:
     - Block new **long options** in that direction
     - Allow spreads only if:
       - `advisor_component` is still strong (≥ threshold)
       - POP and liquidity requirements are met
   - Scale conviction down for overextended situations

7. **Generate candidates** (in `advisor.py`):
   
   If instrument type is `LONG_CALL`/`LONG_PUT`:
   - Filter ORATS Strikes by DTE ∈ `[30, 60]`
   - For each expiry:
     - If `trend_regime_tag == "bull"/"bear"` AND `vol_regime_tag == "cheap"`:
       - Target deltas ∈ `[0.35, 0.50]` (slightly OTM)
     - Otherwise:
       - Target deltas ∈ `[0.50, 0.65]` (ATM/ITM)
   - Use ORATS greeks, bid/ask, value to compute:
     - Entry debit
     - Breakeven
     - Max theoretical profit/loss
     - Estimated POP (IV-based)
   
   If instrument type is `BULL_PUT_SPREAD`/`BEAR_CALL_SPREAD`:
   - Filter ORATS Strikes by DTE ∈ `[30, 100]` (30–60 for leveraged ETFs)
   - For each expiry:
     - Target short leg delta ∈ `[0.15, 0.30]`
     - Choose long leg at fixed width (e.g. $5–$10) from short strike
   - Use ORATS greeks/bid/ask to compute:
     - Entry credit
     - Max profit
     - Max loss  
     - Estimated POP
   
   **Filter by POP:**
   - Normal spreads: `POP ≥ 60–65%`
   - Leveraged ETF spreads: `POP ≥ 70–75%`
   
   **Filter by liquidity/quality:**
   - Use `LiquidityFeatures` to reject low-quality options
   
   Output: List of `CandidateTrade` objects for this symbol.

### 1.4 Conviction Calculation & Filtering

For each `CandidateTrade`:

1. Compute **conviction**:

   - **Normal case**:
     ```text
     conviction =
         0.6 * advisor_component
       + 0.3 * sentiment_score
       + 0.1 * macro_score
     ```

   - **Quant-first rule**:
     - If `advisor_component < 60`:
       - Cap `conviction` at 69.9 (cannot reach ≥70 if quant signals are weak)
       - Add flag `"quant_first_rule_applied"`

   - **Conflict rule** (ORATS strong vs. sentiment very negative):
     - If `advisor_component ≥ 82` AND `sentiment_score ≤ 30`:
       - Use heavier quant weight:
       ```text
         conviction_conflict =
             0.7 * advisor_component
           + 0.2 * sentiment_score  
           + 0.1 * macro_score
         
         conviction = min(conviction_conflict, 82.0)
       ```
       - Add flag `"conflict_news_vs_quant"`

2. Apply preliminary filter:
   - Drop candidates with `conviction < current_min_conviction` (from settings table, default 70.0)

### 1.5 Global Selection & Daily Caps

After all symbols' candidates have conviction:

1. **Combine** all candidates across all symbols into one list
2. **Sort** by `conviction` descending
3. Apply global constraints in sequence:

   - **Max new trades per day**: `max_new_trades_per_day` (from settings, default 3)
   - **Max open positions per symbol**: `max_positions_per_symbol` (from settings, default 2)  
   - **Max leveraged ETF spreads**: `max_leveraged_spread_positions` (from settings, default 2)

4. For each candidate (in conviction-desc order):
   - Check:
     - How many positions already open for that symbol (from DB)
     - How many leveraged ETF positions already active (sum across all leveraged symbols)
   - If accepting this candidate would violate constraints → skip
   - Otherwise → accept and increment counters
   - Stop when:
     - Daily new trades limit reached, OR
     - Top 3–5 viable trades collected

5. **Per-symbol display behavior** (in UI):
   - At most **one main idea per symbol** shown in main table
   - Optionally allow "More ideas for SPY/QQQ" drawer with alternatives

6. If **no candidates** survive all filters → UI shows "No trade right now"

### 1.6 Output

- Create `Scan` record in DB with status, start/end time, session type
- For each selected candidate:
  - Create `Recommendation` record with all details and scores
- Update UI/top ideas table

---

## 2. Sentiment Pipeline (Hourly + Events)

### 2.1 Trigger

- Every **hour** during US market hours
- At **market open** (first scan of the day)
- After **major macro events** (CPI, Fed, etc., if detected)

### 2.2 Inputs

- Symbol universe from DB
- Latest **ORATS-based SymbolFeatureBundle** for each symbol
- Latest **macro summary**
- News/social headlines from:
  - News API (Google News, Bloomberg, etc.)
  - Social APIs (Reddit, Twitter) - mainly for single stocks
  - Weighted appropriately (more analyst/macro news for indices/ETFs, more social for single stocks)

### 2.3 Steps

For each symbol in universe:

1. **Gather headlines**:
   - Use `news_client.py` or similar
   - Weight: Analyst news > Social for indices/ETFs
   - Weight: Social > Analyst news for single stocks
   - Limit to recent (last 24 hours) relevant headlines

2. **Build NewsSentimentRequest**:
   - Include:
     - `symbol`, `is_index_or_etf` flag
     - `price_context` (last price, changes)
     - `orats_context` (vol regime, trend, etc.)
     - `macro_summary` (risk-on/off score)
     - `headlines` (list of headline items)
     - `recent_sentiment_history` (last 3 scores)

3. **Call News & Sentiment LLM** (Model A):
   - Use `llm_client.py`
   - Pass structured request with field explanations
   - Request low-temperature reasoning-focused response
   - Expect JSON response matching `NewsSentimentResponse`

4. **Parse NewsSentimentResponse**:
   - Store `sentiment_score` (0–100)
   - Store `tone_tag` ("very_bearish" to "very_bullish")  
   - Store `summary_bullets` and `risk_flags`
   - Store in `sentiment_snapshots` DB table

### 2.4 Rules

- If LLM fails for a symbol → mark that symbol's sentiment as unavailable
- If sentiment unavailable → that symbol produces no new recommendations in the next scan
- Cache results in DB for use by other processes

---

## 3. Macro Pipeline (Daily)

### 3.1 Trigger

- Once **daily**, early morning ET (e.g. 7:30 AM) before markets open
- Via scheduler

### 3.2 Inputs

- FRED API key and endpoints

### 3.3 Steps

1. **Fetch required FRED series**:
   - Interest rates (Fed funds, 2y, 10y)
   - Yield curve data
   - Risk-on/off proxies if available

2. **Compute MacroSnapshot**:
   - `risk_on_off_score` (0–100, based on credit spreads, equity performance, etc.)
   - `rates_trend_tag`: `"rising" | "falling" | "flat"`
   - `curve_tag`: `"normal" | "inverted" | "flat"`

3. **Persist to DB**:
   - Create `MacroSnapshot` record with date and computed values
   - This becomes the "current" macro data for all processes

### 3.4 Usage

- Used by all scans during the day as `macro_score`
- Used by exit decisions to detect regime changes
- Updated once per day regardless of market activity

---

## 4. Advisor Pipeline (Per Symbol Per Scan)

This is the detailed internal logic that executes steps 4-7 in Section 1.3 above.

### 4.1 Input

- `SymbolFeatureBundle` (from step 1.3.2)
- `SentimentSnapshot` (from step 1.3.3)
- Symbol type (to know if it's leveraged ETF)

### 4.2 Output

- Zero or more `CandidateTrade` objects with conviction scores

### 4.3 Rules Applied

- Direction classification logic
- Instrument type selection based on vol regime and symbol type
- DTE and delta filtering
- POP thresholds
- Liquidity filtering
- Don't-chase logic
- Conviction calculation with quant-first and conflict rules

---

## 5. Exit Pipeline (Per Position)

### 5.1 Trigger

- On each **15-minute scan** for positions that have:
  - Significant P&L changes since last check
  - DTE/earnings/time thresholds approaching
  - Gap move detection at open (separate pipeline)
- Can also be triggered manually by user

### 5.2 Inputs

For each **open position**:

- Position details (from DB):
  - `strategy_type`, `expiry_date`, `dte_at_entry`, `entry_price`, etc.
- Current market data (from Tradier/Tradier-equivalent):
  - Current option prices
  - P&L calculation
  - Current DTE
- Updated ORATS data (from current scan cycle):
  - New `SymbolFeatureBundle` with fresh features
- Updated sentiment (from sentiment service):
  - New `SentimentSnapshot` for the symbol
- Updated macro (from macro service):
  - Current `MacroSnapshot`  
- Previous stored scores:
  - `conviction_entry`, `advisor_component_entry`, etc.
  - `conviction_now` and others from last evaluation

### 5.3 Steps

1. **Recompute feature bundle** for the symbol (same as entry logic)

2. **Compute current scores**:
   - `conviction_now` using same formula as entry
   - Update all component scores (advisor, sentiment, macro)

3. **Compute risk flags** (via `exits.py`):
   - `near_earnings_window` (from feature bundle)
   - `macro_shift_against` (comparing entry vs now macro scores)
   - `vol_regime_changed` ("up" | "down" | "flat" from comparing entry IV to now)
   - `overextended_price_move` (checking if recent move was >1.5 ATR)
   - `within_7_dte_and_loss` (DTE ≤ 7 AND P&L < 0)
   - `leveraged_etf` (is position in TQQQ/SQQQ/SPXL?)

4. **Apply hard rules**:
   - If `within_7_dte_and_loss` = true → `allowed_actions = ["EXIT_NOW"]` only (no LLM choice)
   - If `time_stagnation` (≥50% DTE used, P&L flat, conviction down) → lean toward exit
   - If `near_earnings_window` AND `DTE ≤ 14` → increase exit bias

5. **Build ExitDecisionRequest**:
   - Include entry state, current state, risk flags, ORATS context
   - Include `allowed_actions` (filtered by hard rules above)
   - Include field explanations for LLM

6. **Call Exit Decision LLM** (Model B):
   - Pass request to LLM
   - LLM chooses one action from `allowed_actions`
   - LLM provides reason

7. **Apply decision**:
   - Store chosen action and reason in position record
   - Display in UI as badge/indicator
   - If LLM fails → use rule-based fallback and mark "Rule-based exit (LLM failed)"

### 5.4 AVERAGE_DOWN_ONCE Gatekeepers

`AVERAGE_DOWN_ONCE` is only offered when ALL of:

- `conviction_now ≥ 75` (strong current conviction)
- Position not within 7 days of earnings (for single stocks)
- `macro_score_now ≥ 40` (not heavily against trade)
- Price move against entry ≤ ~1.5 ATR(20) 
- Position risk after averaging down remains within portfolio caps
- Portfolio-level risk still within bounds after averaging down

If any fails → `AVERAGE_DOWN_ONCE` not even shown to LLM.

---

## 6. Gap Check Pipeline (At Open)

### 6.1 Trigger

- Once at **market open** (first few minutes after 9:30 AM ET)

### 6.2 Inputs

- All open positions from previous day
- Overnight price moves (current open vs. prior close)
- ATR(20) for each underlying

### 6.3 Steps

For each position:

1. **Compute gap move** in ATR units:
   - `gap_atr = abs(open_price - prior_close) / atr_20`

2. **Flag significant gaps** (e.g., `gap_atr > 1.5–2.0`):
   - Trigger immediate exit evaluation for those positions
   - Use same pipeline as Section 5 but prioritized

3. **Display urgent alerts** in UI for affected positions

### 6.4 Rules

- Only affects positions with significant overnight moves
- Does not affect all positions during regular checks

---

## 7. LLM Orchestration Pipeline

### 7.1 Models & Roles (Logical)

- **Model A** – News & Sentiment:
  - Input: `NewsSentimentRequest`
  - Output: `NewsSentimentResponse`
  - Role: Analyze sentiment from news/social
  
- **Model B** – Exit Decisions:  
  - Input: `ExitDecisionRequest`
  - Output: `ExitDecisionResponse`
  - Role: Choose from allowed actions with reasoning

- **Model C** – Explanations:
  - Input: `TradeExplanationRequest`, `ExitExplanationRequest`
  - Output: `TradeExplanationResponse`, `ExitExplanationResponse`
  - Role: Convert numeric analysis to readable text

### 7.2 Parallelism Strategy

- Use `asyncio.gather()` with concurrency limits
- For sentiment updates: concurrent calls per symbol (limit 3–5)
- For exit decisions: concurrent calls per position (limit based on system resources)
- For explanations: usually requested on-demand by user

### 7.3 Failure Handling

- **News/exit LLM failures** → Python fallback to rule-based decisions
- **Explanation LLM failures** → show numeric data without explanation
- All failures logged and flagged in UI as appropriate

---

## 8. Key Implementation Rules

1. **ORATS is single source of truth** for greeks, IV/HV, skew, earnings, liquidity (not Tradier)
2. **No auto-execution** – all positions are manually marked as executed by user
3. **Quant-first** – if advisor_component < 60, conviction cannot reach ≥70
4. **7 DTE loss rule** – hard exit when DTE ≤ 7 AND trade is in loss
5. **Leveraged ETF restrictions** – spreads only, higher thresholds, position caps
6. **LLMs as assistants** – they decide sentiment/actions within constraints; Python enforces hard rules

This document defines the exact behavior that must be implemented.
Any deviation from these workflows requires explicit changes to this spec first.