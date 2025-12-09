# orats-tradier-advisor – Pipeline Specification

> This file defines the **exact pipelines** for the system.  
> Any AI assistant must follow these steps and data flows and **must not change the logic** unless explicitly instructed.

---

## 0. Overview of Pipelines

The system has several coordinated pipelines:

1. **Market Scan Pipeline (15-min)** – Generates new trade ideas.
2. **Sentiment Pipeline (hourly + events)** – Computes `SentimentScore` for each symbol.
3. **Macro Pipeline (daily)** – Computes `MacroScore`.
4. **Advisor Pipeline (per symbol per scan)** – Uses ORATS + TA + Sentiment + Macro to create and score candidates.
5. **Exit Pipeline (per position)** – Uses ORATS + TA + Sentiment + Macro + LLM to recommend EXIT / HOLD / REDUCE / AVERAGE_DOWN.
6. **Gap Check Pipeline (open)** – Special exit pipeline run on large overnight gaps.
7. **LLM Call Orchestration** – How models are called in parallel and how failures are handled.

Each section below defines: **Trigger → Inputs → Steps → Outputs → Rules**.

---

## 1. Market Scan Pipeline (Every 15 Minutes)

### 1.1 Trigger

- Scheduler triggers **every 15 minutes** during US market hours **if**:
  - `scan_enabled = True`
  - `panic_mode = False`
  - Market is open (per calendar).

### 1.2 Inputs

- Symbol universe from DB:
  - `SPY`, `QQQ`
  - `TQQQ`, `SQQQ`, `SPXL` (leveraged ETFs)
  - Configured stock tickers (5–10 liquid names).
- Latest **ORATS** data for each symbol:
  - Cores, Summaries/Monies, Strikes.
- Latest **price history** for each symbol (for TA).
- Latest **MacroSnapshot** (from Macro Pipeline).
- Latest **SentimentSnapshot** for each symbol:
  - If sentiment is stale or missing → mark `sentiment_ok = False` for that symbol.

If `sentiment_ok = False` for any symbol, that symbol **must not** produce new trade recommendations for this scan.

### 1.3 Steps – Per Symbol

For each symbol in the universe:

1. **Build TA outputs** (local TA module):
   - Compute ADX, ATR, basic regime (“trend” vs “chop”), overextension flags, etc.
   - Result: `TAOutputs`.

2. **Build SymbolFeatureBundle** using ORATS + TA + Macro:
   - Input:
     - `OratsCoreSnapshot`
     - `TAOutputs`
     - `MacroSnapshot`
   - Output:
     - `SymbolFeatureBundle` with:
       - `TrendFeatures`
       - `VolRegimeFeatures`
       - `SkewFeatures`
       - `EarningsFeatures`
       - `LiquidityFeatures`
       - `MacroFeatures`
       - `advisor_component` (0–100) – quant-only score.

3. **Fetch `SentimentSnapshot`** for symbol:
   - If not available or stale → `sentiment_ok = False` → **skip** this symbol for this scan.

4. **Determine direction**:
   - Use:
     - `bundle.trend.trend_regime_tag` (`"bull" | "bear" | "chop"`)
     - `SentimentSnapshot.tone_tag`
     - `bundle.macro.risk_on_off_score`.
   - Output:
     - `direction` = `"bullish" | "bearish" | "neutral"`.
   - If `direction == "neutral"` → **no trades** from this symbol this scan.

5. **Select instrument type** for this symbol/direction:

   - If symbol is leveraged ETF (`TQQQ`, `SQQQ`, `SPXL`):
     - If `direction == "bullish"` → `BULL_PUT_SPREAD`.
     - If `direction == "bearish"` → `BEAR_CALL_SPREAD`.
     - Else → no trades.

   - Else (non-leveraged):
     - If `VolRegimeFeatures.vol_regime_tag == "cheap"`:
       - Prefer **long options**:
         - `LONG_CALL` if bullish
         - `LONG_PUT` if bearish.
     - If `vol_regime_tag == "expensive"`:
       - Prefer **credit spreads**:
         - `BULL_PUT_SPREAD` if bullish
         - `BEAR_CALL_SPREAD` if bearish.
     - If `vol_regime_tag == "normal"`:
       - Default to spreads (conservative) with same mapping as above.

   - If no valid instrument type (e.g. symbol neutral or invalid regime) → skip.

6. **Apply “don’t chase” logic**:
   - From `TAOutputs` and price:
     - If price is **> ~2 ATR(20)** beyond last pullback in trade direction:
       - New **long options** in that direction are **blocked**.
       - Spreads are allowed only if:
         - `advisor_component` is strong (≥ threshold), and
         - POP and liquidity thresholds are met.
       - Conviction will be scaled down for “chasing” setups.

7. **Generate per-symbol Candidates**:

   - If instrument type is `LONG_CALL` or `LONG_PUT`:
     - Use `build_long_option_candidates(...)`:
       - Filter ORATS Strikes by DTE ∈ `[30, 60]`.
       - For each expiry:
         - If **trend very strong and vol cheap**:
           - Target delta ∈ `[0.35, 0.50]` (slightly OTM).
         - Otherwise:
           - Target delta ∈ `[0.50, 0.65]` (ATM/ITM).
       - Use ORATS greeks, IVs, and prices to compute:
         - Entry debit
         - Break-even
         - Max theoretical loss (premium)
         - Rough POP (based on IV distribution).
       - Wrap results in `CandidateTrade`.

   - If instrument type is `BULL_PUT_SPREAD` or `BEAR_CALL_SPREAD`:
     - Use `build_spread_candidates(...)`:
       - Normal symbols:
         - DTE ∈ `[30, 100]`.
       - Leveraged ETFs:
         - DTE ∈ `[30, 60]` (narrower).
       - For each expiry:
         - Choose short leg with delta ∈ `[0.15, 0.30]`.
         - Choose long leg at a fixed width (e.g. $5–$10) beyond short strike.
       - Use ORATS data to compute:
         - Entry credit
         - Max profit
         - Max loss
         - POP (IV-based)
         - Margin requirements.

   - **Filter by POP:**
     - Normal spreads:
       - `POP ≥ min_pop_normal_spread` (e.g. 0.60–0.65).
     - Leveraged ETF spreads:
       - `POP ≥ min_pop_leveraged_spread` (e.g. 0.70–0.75).
   - **Filter by Liquidity:**
     - Use `LiquidityFeatures` (plus strike-level spread widths, OI, volume).
     - Reject low-liquidity or wide markets.

   - Output:
     - A list of `CandidateTrade` per symbol.

---

### 1.4 Conviction Calculation & Candidate Filtering

For each `CandidateTrade`:

1. Compute **conviction**:

   - Let:
     - `A = advisor_component` (0–100)
     - `S = SentimentScore` (0–100)
     - `M = MacroScore` (0–100, from MacroFeatures.risk_on_off_score)

   - **Quant-first rule**:
     - If `A < 60`:  
       → `conviction = min(0.6*A + 0.3*S + 0.1*M, 69.9)`  
       → cannot reach `≥ 70`.

   - **Conflict rule** (`A ≥ 82` AND `S ≤ 30`):
     - Use heavier quant weight:
       - `conviction_conflict = 0.7*A + 0.2*S + 0.1*M`
       - `conviction = min(conviction_conflict, 82.0)`.

   - **Normal case**:
     - `conviction = clamp(0.6*A + 0.3*S + 0.1*M, 0, 100)`.

2. Attach `conviction` to `CandidateTrade`.

3. Preliminary filter:
   - Drop candidates with `conviction < min_conviction` (default 70).

4. In **choppy regimes**:
   - If `TrendFeatures.trend_regime_tag == "chop"`:
     - Optionally enforce stricter rule:
       - Require `conviction ≥ 80` to consider the trade.
     - This reflects the preference to **stand aside in chop** unless conviction is extreme.

---

### 1.5 Global Selection & Daily Caps

After all symbols’ candidates have conviction:

1. **Combine** all candidates across symbols into one list.
2. **Sort** by `conviction` descending.
3. Apply global constraints:

   - Maximum **new trades per day**:  
     - `max_new_trades_per_day = 3`.

   - Maximum **open positions per symbol**:  
     - `max_positions_per_symbol = 2`.

   - Maximum **leveraged ETF spreads**:
     - `max_leveraged_spread_positions = 1–2` (configurable).

4. For each candidate (in order):

   - Check:
     - Already open positions for that symbol (from DB).
     - If symbol is leveraged ETF:
       - Check leveraged spread count.
   - If the candidate would violate per-symbol or leveraged caps → **skip**.
   - Otherwise:
     - Select candidate.
     - Increment counts:
       - Daily new trades count.
       - Symbol-specific position count.
       - Leveraged spreads count (if applicable).
   - Stop when:
     - Daily new trades count ≥ `max_new_trades_per_day`, or
     - 3–5 top trades collected.

5. **Per-symbol display behavior**:

   - At most **one main idea per symbol + direction** shown in the main “Top Ideas” table.
   - Optionally allow a “More ideas for SPY/QQQ” drawer showing alternatives (e.g. long vs spread).

6. If **no candidate** survives constraints:

   - Show **“No trade right now”** in UI.

---

## 2. Sentiment Pipeline (Hourly + Events)

### 2.1 Trigger

- Every **hour** during US market hours.
- At **market open**.
- After major macro events (Fed, CPI, etc.).

### 2.2 Inputs

- Symbol universe.
- Latest **ORATS-based SymbolFeatureBundle** per symbol (or simplified context).
- Latest **macro summary** (MacroSnapshot).
- Source feeds for:
  - News (Google / other news APIs).
  - Analyst headlines.
  - Social (Reddit/Twitter) where applicable.

### 2.3 Steps

For each symbol:

1. Gather **headline items**:
   - `title`, `snippet`, `url`, `timestamp`, `source`.

2. Build `OratsContextForLLM`:

   - Volatility context:
     - `iv_30d`, `hv_20d_ex_earn`, `iv_hv_ratio`, `iv_percentile_1y`, `iv_vs_spy_ratio`.
   - Earnings context:
     - `weeks_to_next`, `implied_earnings_move_pct`, `hist_avg_move_pct`, `hist_move_std_pct`.
   - Trend context:
     - 1m/6m returns, `trend_regime_tag`.
   - Liquidity context:
     - `stock_volume_tag`, `options_liquidity_tag`, `orats_confidence_tag`.
   - `field_explanations`: mapping of each field to a short English description.

3. Construct `NewsSentimentRequest` with:

   - `symbol`, `is_index_or_etf`
   - `price_context` (recent price changes)
   - `orats_context`
   - `macro_summary`
   - Relevant `headlines`
   - `recent_sentiment_history` (last few scores)

4. Call **News & Sentiment LLM** (Model A) asynchronously.

5. Parse `NewsSentimentResponse`:

   - `sentiment_score` (0–100)
   - `tone_tag`
   - `summary_bullets`
   - `risk_flags`

6. Persist `SentimentSnapshot` in DB.

### 2.4 Failure Handling

- If LLM call fails or is invalid:
  - Mark `sentiment_ok = False` for that symbol.
  - During next scan, that symbol **must not** produce new recommendations.
  - UI should show that sentiment is unavailable.

---

## 3. Macro Pipeline (Daily)

### 3.1 Trigger

- Once daily, early morning ET (before market open).

### 3.2 Inputs

- FRED data:
  - Rates, yield curve, inflation, etc.

### 3.3 Steps

1. Fetch required FRED series.
2. Compute:
   - `risk_on_off_score` (0–100).
   - `rates_trend_tag` – `"rising" | "falling" | "flat"`.
   - `curve_tag` – `"normal" | "inverted" | "flat"`.
3. Persist as `MacroSnapshot`.

### 3.4 Usage

- MacroScore is injected into:
  - **Entry** conviction calculations.
  - **Exit** decisions via LLM and rule-based pre-filters.
- Macro mostly influences:
  - Index/ETF trades more than single stocks.

---

## 4. Exit Pipeline (Per Position)

### 4.1 Trigger

- On each **15-minute scan** for positions that:
  - Have significant P&L changes, or
  - Have DTE/earnings/time thresholds crossed.
- On special **gap check** at open (see Gap Pipeline).

### 4.2 Inputs

For each **open position** (executed trade):

- Position details:
  - `strategy_type`
  - entry timestamp, entry DTE
  - strikes, expiry, quantity
- P&L & current state:
  - Current option prices & underlying from Tradier.
  - Time to expiry.
- Updated ORATS data:
  - New `SymbolFeatureBundle`.
- Updated Sentiment/ Macro:
  - Latest `SentimentSnapshot`.
  - Latest `MacroSnapshot`.
- Previous stored:
  - `conviction_entry`.
  - `advisor_component_entry`.
  - `sentiment_score_entry`.
  - `macro_score_entry`.

### 4.3 Pre-filter & Hard Rules

Before LLM:

1. Recompute `conviction_now` using the same formula as for entries.
2. Compute `pnl_pct`, `dte_now`, and risk flags:
   - `near_earnings_window`
   - `macro_shift_against`
   - `overextended_price_move`
   - `within_7_dte_and_loss`
   - `leveraged_etf`
3. Determine allowed actions:

   - Base actions: `EXIT_NOW`, `HOLD`, `REDUCE_SIZE`.
   - `AVERAGE_DOWN_ONCE` is allowed **only if**:
     - `conviction_now ≥ 75`.
     - Not within 7 days of earnings (for single stocks).
     - Macro not heavily against trade.
     - Move against entry ≤ ~1.5 ATR(20).
     - Position-level & portfolio-level risk remain within configured caps.

4. Time-based hard rule:

   - If `DTE ≤ 7` AND position is in **loss**:
     - System must recommend **`EXIT_NOW`**.
     - LLM cannot override this.

5. For stagnant trades:
   - If ≥ ~50% of original DTE is gone,
   - P&L ~ flat,
   - Conviction_now significantly lower than at entry:
     - Prefer `EXIT_NOW` or `REDUCE_SIZE` over HOLD.

If no actions remain valid (should be rare), default to `EXIT_NOW`.

### 4.4 LLM Exit Decision (Model B)

1. Build `ExitDecisionRequest` with:

   - `symbol`, `strategy_type`
   - `allowed_actions`
   - `entry_state`
   - `current_state`
   - `orats_context` (LLM-friendly ORATS fields + explanations)
   - `ta_context`
   - `risk_flags`

2. Call Exit LLM with **low temperature**, high reasoning.

3. Parse `ExitDecisionResponse`:

   - `chosen_action` ∈ `allowed_actions`
   - `reason`

4. Save `chosen_action` and `reason` to DB and expose to UI as:

   - Badge on the position row.
   - Optional popup or highlight.

### 4.5 Failure Handling

- If LLM fails (timeout, invalid JSON, nonsense):

  - Fallback to **rule-based decision** using deterministic thresholds.
  - Mark decision as:
    - `"Rule-based exit: EXIT_NOW (LLM failed)"` (or HOLD/REDUCE_SIZE accordingly),
    - Show a **yellow warning badge** in UI.

---

## 5. Gap Check Pipeline (At Open)

### 5.1 Trigger

- Once at market **open**, before regular 15-minute scans.

### 5.2 Inputs

- All open positions.
- Prior-day close and current open price.
- ATR(20) for each underlying.

### 5.3 Steps

For each position:

1. Compute gap move in units of ATR(20):
   - `gap_atr = |open_price - prior_close| / ATR(20)`.

2. If `gap_atr` ≥ threshold (e.g., 1.5–2.0):

   - Flag position as “gap candidate”.
   - Run **Exit Pipeline** immediately for this position:
     - Recompute features, sentiment, macro.
     - Build `ExitDecisionRequest`.
     - Call LLM or fallback rules.

3. Display urgent exit signals in UI (e.g. popup, highlight).

---

## 6. LLM Orchestration – Parallel Calls & Behavior

### 6.1 Models and Roles

- **Model A** – News & Sentiment:
  - Input: `NewsSentimentRequest`.
  - Output: `NewsSentimentResponse`.

- **Model B** – Exit Decision:
  - Input: `ExitDecisionRequest`.
  - Output: `ExitDecisionResponse`.

- **Model C** – Explanations:
  - Input: e.g. `TradeExplanationRequest`, `ExitExplanationRequest`.
  - Output: explanation text.
  - (Can reuse Model B with different prompts.)

### 6.2 Parallelism Strategy

- Use async HTTP client (`httpx` or equivalent) + `asyncio`.

#### Sentiment

- For symbols needing sentiment refresh:
  - Create tasks: `fetch_sentiment_for_symbol(symbol)`.
  - Use `asyncio.gather` with concurrency limit (e.g. 3–5).

#### Exits

- For positions requiring re-evaluation:
  - Create tasks: `decide_exit_for_position(position_id)`.
  - Use `asyncio.gather` with a smaller concurrency limit if needed.

#### Explanations

- Non-critical; can run on demand when user opens a trade detail drawer.
- Use same pattern but do not block core logic on explanation completion.

### 6.3 Failure Policy

- **Sentiment LLM failure**:
  - Mark `sentiment_ok = False`.
  - That symbol **must not** generate new recommendations that scan.
- **Exit LLM failure**:
  - Fallback to rule-based exit logic.
  - Mark decision with yellow badge: LLM failed; rule-based used.
- **Explanation LLM failure**:
  - Show numerical data without explanation; optionally show a message:
    - “Text explanation unavailable.”

---

## 7. Non-Negotiable Rules for Implementations

Any AI or developer implementing this system must:

1. Use **ORATS** for greeks and option analytics, **not Tradier**.
2. Respect all **hard risk rules**:
   - Quant-first (no sentiment-only trades).
   - Conflict handling (cap conviction when ORATS strong & sentiment ugly).
   - 7 DTE loss → exit.
   - Leveraged ETF spread caps & stricter filters.
3. Respect **max 3 new trades per day** and **per-symbol / leveraged caps**.
4. Never introduce **auto-execution** of orders.
5. Use **LLMs only** for:
   - News & sentiment.
   - Exit decisions within allowed action set.
   - Human-readable explanations.
   - Never for raw pricing / math / greeks.

This file should be treated as the canonical pipeline description. Any deviation from this behavior must be explicitly requested by the user.