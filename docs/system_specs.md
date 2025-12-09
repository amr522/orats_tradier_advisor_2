Here’s a single file you can drop into a new repo and feed to VS Code / AI as the master spec for implementation.

⸻

Filename: SYSTEM_SPEC_ORATS_TRADIER_ADVISOR.md

# orats-tradier-advisor – System Specification

> This document is the **source of truth** for implementing the `orats-tradier-advisor` project.  
> Any AI assistant (VS Code, etc.) should follow this spec closely.

---

## 0. High-Level Overview

Local-only, Dockerized options **advisory** system (no auto-execution) that:

- Scans **SPY, QQQ, 5–10 liquid stocks, and leveraged ETFs TQQQ/SQQQ/SPXL**.
- Uses **ORATS** (primary analytics: greeks, IV/HV, skew, earnings, etc.).
- Uses **Tradier** only for **live quotes / P&L**, not for greeks.
- Uses **FRED** macro data for a daily risk-on/off macro score.
- Uses **LLMs** (DeepSeek or similar) to:
  - Analyze **news + social sentiment**.
  - Help with **exit vs hold vs average down** decisions.
  - Generate **human explanations** for trades and exits.

Core behavior:

- Scans every **15 minutes during US market hours**.
- Sentiment refresh **every hour** during market hours, plus at open and after major events.
- Suggests **3–5 best trades** (or none) with a **conviction score (0–100)**.
- Tracks **executed trades** and monitors them for **exit signals**.

No orders are placed; this is **advice only**.

---

## 1. Core Trading Logic – Summary

### 1.1 Universe

- Indices/ETFs:
  - `SPY`, `QQQ`
- Leveraged ETFs (spreads only, no long naked options):
  - `TQQQ`, `SQQQ`, `SPXL`
- Single stocks:
  - 5–10 **highly liquid** names (configurable, e.g. AAPL, MSFT, TSLA, etc.).

Universe is stored in DB and editable from a **Settings page**.

---

### 1.2 Timeframe & Strategies

- **Timeframe:** Swing trading with ~**30–100 DTE**.
- Strategies:
  1. **Directional long options**:
     - Long calls for bullish
     - Long puts for bearish
     - DTE ~ **30–60 days**
  2. **Credit spreads**:
     - Bull put spreads for bullish
     - Bear call spreads for bearish
     - DTE ~ **30–100 days** (30–60 for leveraged ETFs)

**Special for leveraged ETFs (TQQQ, SQQQ, SPXL):**

- Only **credit spreads**, no long calls/puts.
- Higher POP & conviction thresholds.
- Narrower DTE and **max 1–2 concurrent leveraged ETF spreads**.

---

### 1.3 Scan & Sentiment Schedule

- **Market scan:**
  - Every **15 minutes** during US market hours (9:30–16:00 ET, plus logic aware of weekends/holidays).
- **Sentiment refresh:**
  - Once per **hour** during market hours.
  - Always at the **open**.
  - After major events (Fed, CPI, big scheduled macro data).
- **Macro (FRED) refresh:**
  - **Once per day** early morning ET, cached.

The system is **aware of market hours** and will:

- Run scheduled scans only in those windows.
- Still allow **manual scans** outside hours, but label data as **stale / last close**.

---

## 2. Scores & Regimes

The system uses multiple **0–100 scores** per symbol:

- `TrendScore`
- `VolRegimeScore`
- `SkewScore`
- `EarningsRiskScore`
- `LiquidityScore`
- `MacroScore`
- `SentimentScore`
- `advisor_component` (quant brain; ORATS + TA only)
- `conviction` (final 0–100 including sentiment & macro)

### 2.1 TrendScore

Inputs (from ORATS + TA):

- `stkPxChng1m`, `stkPxChng6m`, `stkPxChng1y`
- `beta1m`, `beta1y`
- `correlSpy1m`, `correlSpy1y`, `correlEtf1m`, `correlEtf1y`
- TA metrics from price:
  - ADX(14)
  - Direction of vol-adjusted moving averages
  - Regime tag: `"bull"`, `"bear"`, `"chop"`

TrendScore is higher when:

- Returns are positive over 1m/6m,
- ADX indicates a strong trend,
- Price is in a clear up/down channel (not chop).

---

### 2.2 VolRegimeScore

Inputs (from ORATS Cores/Summaries):

- `iv30d`, `iv60d`, `iv90d`, `iv6m`, `iv1y`
- `orHvXern20d`, `orHvXern60d`, `orHvXern252d`
- `ivPctile1y` (main)
- `ivHvXernRatio` (current IV/HV)
- `ivSpyRatio`, `ivEtfRatio` (IV vs SPY/sector)
- Simple term-structure slope: `iv30d - iv90d`

Tags:

- `"cheap"` if low IV percentile and iv/hv ratio near or below 1.
- `"expensive"` if high IV percentile and iv/hv ratio significantly >1.
- `"normal"` otherwise.

VolRegimeScore summarises how **cheap or expensive options are** relative to their own history and to SPY/sector.

---

### 2.3 SkewScore

Inputs (from ORATS):

- `slope` (30d skew), `slopepctile`, `slopeavg1m`, `slopeavg1y`
- `deriv` and similar curvature fields

Tags:

- `"puts_rich"` if negative slope with high magnitude and high percentile.
- `"calls_rich"` if positive slope with high magnitude and high percentile.
- `"balanced"` otherwise.
- `wing_risk_tag` can be `"wings_rich"` or `"wings_normal"` based on derivative terms.

SkewScore helps decide:

- Buy vs sell downside vs upside.
- Whether credit spreads have favorable skew.

---

### 2.4 EarningsRiskScore

Inputs:

- `wksNextErn` (weeks to next earnings)
- `impliedEarningsMove` or equivalent
- `absAvgErnMv` (historical avg move)
- `ernMvStdv` (historical std dev of move)

Tags:

- `earnings_risk_tag`:
  - `"none"`: no earnings scheduled.
  - `"far"`: >3 weeks away.
  - `"approaching"`: 1–3 weeks.
  - `"near_small"`: ≤1 week away, implied less extreme than history.
  - `"near_large"`: ≤1 week away, implied move >> historical.

`earnings_window = True` if inside the near earnings window (e.g. ≤1 week).

---

### 2.5 LiquidityScore

Inputs:

- `stkVolu` (stock volume)
- `avgOptVolu20d`
- `oi` (total open interest)
- `mktWidthVol` (IV market width)
- `confidence` (ORATS surface confidence)

Tags:

- `"good"`: high volume, tight markets, high confidence.
- `"ok"`: acceptable.
- `"bad"`: wide markets, low confidence.

Low LiquidityScore will **block** or heavily penalize trades.

---

### 2.6 MacroScore

Inputs (from FRED):

- Fed funds rate level & trend
- 2y vs 10y yields (curve)
- Simple risk-on/off metrics (can use credit spread proxies, etc.)

Output:

- `risk_on_off_score` (0–100)
- `rates_trend_tag`: `"rising" | "falling" | "flat"`
- `curve_tag`: `"normal" | "inverted" | "flat"`

Used primarily to:

- Adjust conviction for **index/ETF** trades.
- Lightly adjust for single names.

---

### 2.7 SentimentScore (LLM)

From **News & Sentiment LLM** (Model A):

- Source data:
  - News & analyst headlines (more weight for indices).
  - Reddit/Twitter (more weight for single stocks).
- LLM reads headlines & a **compact ORATS/TA context** (human-readable field names and explanations).
- Outputs:
  - `sentiment_score` (0–100)
  - `tone_tag`: `"very_bearish" | "bearish" | "neutral" | "bullish" | "very_bullish"`
  - Short bullet summary and risk flags.

---

### 2.8 advisor_component & conviction

`advisor_component`:

- 0–100 score based **only** on:
  - TrendScore
  - VolRegimeScore
  - SkewScore
  - EarningsRiskScore
  - LiquidityScore
  - Estimated POP & payoff quality

This is the **pure quant brain** – no sentiment, no macro.

`conviction` combines everything:

```text
conviction (normal case) =
    0.6 * advisor_component
  + 0.3 * SentimentScore
  + 0.1 * MacroScore

Quant-first rule:
	•	If advisor_component < 60:
	•	Sentiment cannot push conviction to ≥70.
	•	Conviction is capped at 69.9.

Conflict rule (strong ORATS vs bad sentiment):
	•	Define:
	•	orats_strong if advisor_component ≥ 82
	•	sentiment_very_negative if SentimentScore ≤ 30

If both true:
	•	Use heavier ORATS weighting:

conviction_conflict =
    0.7 * advisor_component
  + 0.2 * SentimentScore
  + 0.1 * MacroScore

conviction = min(conviction_conflict, 82.0)

So strong stats with ugly news still show, but capped and marked with a red warning banner.

⸻

3. Entry Logic – Full Pipeline

3.1 Per scan, per symbol

For each symbol:
	1.	Fetch ORATS Cores/Summaries/Strikes.
	2.	Fetch recent price data (for TA).
	3.	Fetch latest macro snapshot (cached daily).
	4.	Fetch latest SentimentSnapshot (hourly; if outdated, refresh or mark unavailable).
	5.	Build SymbolFeatureBundle:
	•	TrendFeatures
	•	VolRegimeFeatures
	•	SkewFeatures
	•	EarningsFeatures
	•	LiquidityFeatures
	•	MacroFeatures
	•	advisor_component (0–100)
	6.	Determine direction:
	•	Combine Trend + Sentiment + Macro.
	•	Output: "bullish", "bearish", or "neutral".
	7.	If direction is "neutral" → no trades for this symbol on this scan.
	8.	Choose instrument type:

	•	If symbol is leveraged ETF (TQQQ/SQQQ/SPXL):
	•	Spreads only:
	•	Bull put spread for bullish
	•	Bear call spread for bearish
	•	Else:
	•	If VolRegime "cheap" and strong Trend:
	•	Prefer long options (calls for bullish, puts for bearish).
	•	If VolRegime "expensive":
	•	Prefer credit spreads.
	•	If VolRegime "normal":
	•	Default to spreads (safer), unless you later choose differently.

If no instrument type (e.g., neutral direction) → skip symbol.

⸻

3.2 Strike & DTE selection

DTE filters:
	•	Long options: 30–60 DTE.
	•	Spreads (normal): 30–100 DTE.
	•	Spreads (leveraged ETFs): narrower, e.g. 30–60 DTE.

Long options – dynamic deltas:
	•	If Trend very strong AND VolRegime “cheap”:
	•	Target deltas ≈ 0.35–0.50 (slightly OTM).
	•	Otherwise:
	•	Target deltas ≈ 0.50–0.65 (ATM/ITM).

Use ORATS delta from OratsStrikeRow (NOT Tradier).

Credit spreads:
	•	Bull put spreads:
	•	Short put delta ≈ 0.15–0.30.
	•	Long put lower by fixed dollar width (e.g. $5–$10).
	•	Bear call spreads:
	•	Short call delta ≈ 0.15–0.30.
	•	Long call above by fixed width.

Use ORATS greeks, bid/ask, theo, etc. to compute:
	•	Entry credit/debit.
	•	Max profit.
	•	Max loss.
	•	Estimated POP (IV-based).

⸻

3.3 “Don’t chase” logic

To avoid chasing overextended moves:
	•	Compute:
	•	ATR(20)
	•	Distance from recent swing low/high
	•	Price move in ATR units since last consolidation

If price is > ~2 ATRs beyond last pullback in the direction of the trade and no strong supportive sentiment:
	•	Block new long options in that direction on that symbol.
	•	Allow spreads only if:
	•	advisor_component remains strong,
	•	POP is high,
	•	Liquidity is good.
	•	Also scale conviction down so you never get a “top tick” 95/100 signal.

⸻

3.4 POP thresholds & leveraged ETF rules

Normal spreads:
	•	Require POP ≥ 60–65%.

Leveraged ETF spreads:
	•	Require POP ≥ 70–75%.
	•	Require conviction ≥ 75 (above your default 70).
	•	Max 1–2 open leveraged ETF spreads across all leveraged symbols.

If these are violated → candidate is rejected.

⸻

3.5 Global filters & daily caps

After constructing candidates for all symbols:
	1.	Compute conviction for each candidate as described above.
	2.	Drop any with conviction < min_conviction (default 70).
	3.	For choppy regimes:
	•	Optionally require conviction ≥ 80 (as a behavior you prefer: stand aside in chop unless conviction is extreme).
	4.	Apply portfolio-level constraints:

	•	Max 3 new trades per day.
	•	Max 2 open positions per symbol.
	•	Max 1–2 leveraged ETF spreads open total.

	5.	Select top trades:

	•	Sort by conviction desc.
	•	Enforce symbol-level and leveraged constraints.
	•	Keep best 3–5 trades globally.

	6.	Per symbol:

	•	Show one main idea (long or spread).
	•	Optionally allow a “More ideas for SPY/QQQ” drawer with alternative structures.

If no trades survive:
	•	Dashboard shows “No trade right now”.

⸻

4. Exit Logic – Summary

The system only tracks positions that:
	•	Were recommended and
	•	You marked as executed in the UI.

4.1 Exit triggers

For each open position, the system reevaluates periodically (at least every scan, plus special checks):
	1.	Recomputes:
	•	Fresh SymbolFeatureBundle
	•	Updated SentimentScore
	•	Updated MacroScore
	•	conviction_now using same formula as entries
	2.	Computes:
	•	P&L % vs max loss (spreads) or vs paid premium (longs).
	•	DTE remaining and days in trade.
	•	Whether price or vol had big moves (gap moves).
	•	Whether near earnings window.
	3.	Applies hard rules and flags:

	•	Spread TP region:
	•	When P&L is in 50–70% of max profit zone, the system will:
	•	Run a detailed re-evaluation.
	•	Suggest either “take profit” or “hold longer” based on updated signals.
	•	7 DTE loss rule:
	•	If DTE ≤ 7 and trade is in loss:
	•	System must recommend EXIT_NOW, regardless of LLM view.
	•	Time-based stagnation:
	•	If ≥ ~50% of original DTE used and P&L near breakeven and conviction dropped:
	•	Lean toward EXIT instead of sitting.

Everything then feeds into the Exit LLM decision.

⸻

4.2 Allowed exit actions (LLM-limited)

Actions LLM can choose from (per position):
	•	EXIT_NOW
	•	HOLD
	•	REDUCE_SIZE
	•	AVERAGE_DOWN_ONCE (only if strict conditions met)

No automatic rolls in v1.
The system can show you how a roll would look, but does not recommend ROLL_OUT as an official action in v1.

Average down guardrails:

AVERAGE_DOWN_ONCE is allowed only if ALL of:
	•	conviction_now ≥ 75
	•	Not within 7 days of earnings for single stocks.
	•	MacroScore not strongly against you (e.g. ≥ 40 for bullish trades).
	•	Move against you ≤ ~1.5 ATR(20).
	•	Position risk after averaging down remains within sane fraction of your $50k pot.
	•	Portfolio risk across positions stays within a cap (e.g., ≤10% of that pot at max risk).

If any fails → AVERAGE_DOWN_ONCE not even offered as an option to LLM.

⸻

4.3 LLM-based exit decision

Python builds an ExitDecisionRequest with:
	•	Entry state (scores, price, conviction at entry).
	•	Current state (scores, price, conviction now, DTE, P&L, flags).
	•	Allowed actions (pre-filtered).
	•	Compact ORATS + TA context with human-readable field names.
	•	Risk flags (near earnings, macro shift, overextended move, etc.).

LLM returns:
	•	chosen_action among allowed ones.
	•	A short reason.

This is treated as the official recommendation and displayed in the UI (badge + optional sound).

If LLM fails (timeout, garbage JSON, etc.):
	•	Python falls back to rule-based decision using deterministic thresholds.
	•	Trade is marked:

"Rule-based exit: EXIT_NOW (LLM failed)" with a yellow warning badge.

⸻

4.4 Overnight gap check

Special behavior at market open:
	•	System checks each open position for large gap moves:
	•	Opening price moved > ~1.5–2 ATR(20) from prior close relative to your trade direction.
	•	For those, it triggers immediate re-evaluation and runs exit decision logic on them early (before the normal 15-min cadence).
	•	This may produce urgent EXIT/REDUCE recommendations soon after open.

⸻

5. LLM Architecture & Parallelism

5.1 Models / Roles

We logically define three LLM roles (can be one or multiple physical models):
	1.	Model A – News & Sentiment LLM
	•	Reads headlines + ORATS/TA context.
	•	Outputs SentimentScore (0–100) and summary.
	•	Runs hourly + at open + major events.
	2.	Model B – Exit / Average-down LLM
	•	Reads exit state, allowed actions, and ORATS context.
	•	Picks one action: EXIT_NOW, HOLD, REDUCE_SIZE, AVERAGE_DOWN_ONCE.
	•	Returns a reason.
	3.	Model C – Explanation LLM (may reuse Model B with different prompt)
	•	Converts numeric features + decisions into human-readable explanations for entries & exits.

All models:
	•	Run at low temperature (very deterministic).
	•	Are configured to favor deep reasoning over short/lazy outputs.

5.2 Payloads (Schemas)

Design Pydantic models for:
	•	NewsSentimentRequest / NewsSentimentResponse
	•	ExitDecisionRequest / ExitDecisionResponse
	•	TradeExplanationRequest / TradeExplanationResponse

All LLM payloads must:
	•	Avoid raw ORATS names like ivHvXernRatio1y.
	•	Use clean keys + short English descriptions (mapping module handles this).

5.3 Parallelism

Implement an async llm_client:
	•	For each batch of sentiment updates → run parallel LLM calls with concurrency limit (e.g. 3–5).
	•	For exit decisions → parallelize across positions needing evaluation that scan.
	•	For explanations → can be lazy (on user click) or in small batches.

Use asyncio.gather with sensible timeouts. Any failure:
	•	For sentiment: mark that symbol’s sentiment as unavailable → no new recommendations that scan.
	•	For exits: fall back to rule-based logic and flag in UI.

⸻

6. UI / UX Requirements (React + TypeScript)
	•	Stack:
	•	React + TypeScript
	•	Modern UI kit (e.g. MUI)
	•	Recharts (or similar) for charts
	•	Default theme:
	•	Dark mode by default (trading style).
	•	Optional light mode toggle.

Main layout
	1.	Top bar:
	•	App name: orats-tradier-advisor.
	•	Market status (OPEN/CLOSED).
	•	Last scan time.
	•	Macro risk-on/off indicator.
	2.	Market overview strip (top):
	•	SPY, QQQ tiles: trend arrow, % change, VolRegime, Sentiment color.
	•	VIX level or equivalent.
	•	Overall day sentiment: colored red/green/grey from combined SPY/QQQ sentiment and options flow.
	3.	Left panel (filters / settings):
	•	Universe filter (symbol, indices vs stocks vs leveraged).
	•	Strategy filters (long vs spreads).
	•	Min conviction slider (default 70).
	•	DTE filters.
	•	Button to open full Settings page.
	4.	Center (Top ideas table):
	•	Columns:
	•	Symbol, strategy type, strikes, expiry, DTE, POP, max profit/loss, conviction (with color bar), key tags (pre-earnings, leveraged, etc.).
	•	Clicking a row opens Trade Detail Drawer.
	5.	Right / bottom pane:
	•	Open Positions panel:
	•	Symbol, strategy type, strikes, DTE remaining.
	•	Entry price, current price, P&L %.
	•	Conviction at entry vs now.
	•	Exit signal (badge: TAKE_PROFIT, EXIT, HOLD, AVERAGE_DOWN_CANDIDATE, etc.).
	•	Tabs:
	•	Logs: recent errors/warnings, API failures, LLM failures.
	•	News & Sentiment: summary per symbol + overall market.
	6.	Trade Detail Drawer:
	•	Price chart (30–90 days).
	•	IV chart (IV30 vs time + percentile).
	•	Key metrics summary.
	•	LLM explanation (few sentences + bullet points).
	•	Button: “Mark as Executed” → creates a tracked position.
	7.	Notifications:
	•	Colored badges for exit signals.
	•	Optional sound / small popup for:
	•	Take-profit triggers.
	•	Urgent exit recommendations (e.g. big gaps, 7 DTE loss rule).
	8.	Exports:
	•	Export today’s recommendations to CSV/Excel.
	•	Export historical recommendations + executed/ignored flags to CSV/Excel.

⸻

7. System Behavior & Rules Recap (Checklist)
	•	NO auto-execution. Advisory only.
	•	Use ORATS for:
	•	Greks
	•	IV/HV
	•	Skew, term structure, earnings metrics
	•	Liquidity & surface quality.
	•	Use Tradier only for:
	•	Underlying quotes, option bid/ask, P&L.
	•	Use FRED once/day for MacroScore.
	•	Use LLMs for:
	•	News & sentiment (Model A).
	•	Exit decisions (Model B) within allowed actions + guardrails.
	•	Human-readable explanations (Model C or reuse B).
	•	Conviction rules:
	•	Base: 0.6 quant + 0.3 sentiment + 0.1 macro.
	•	Quant-first: no conviction ≥70 if advisor_component < 60.
	•	Conflict: ORATS very strong (≥82) & sentiment very negative (≤30) → allow but cap conviction at 82 and show red warning.
	•	Leveraged ETFs:
	•	Spreads only.
	•	Higher POP & conviction thresholds.
	•	Max 1–2 open at once.
	•	Choppy regimes:
	•	Prefer no trades unless conviction ≥80.
	•	7 DTE loss rule:
	•	If DTE ≤ 7 AND trade is losing → recommend EXIT_NOW (hard rule for both spreads & long options).
	•	Max trades:
	•	Max 3 new trades per day.
	•	Max 2 open per symbol.
	•	Max 1–2 leveraged ETF spreads total.
	•	LLM failures:
	•	Sentiment failure → no new recommendations for that scan.
	•	Exit decision failure → Python rule-based exit, marked explicitly in UI.

⸻

8. Implementation Guidance to AI Tools

When using VS Code / AI assistants to implement this system:
	1.	Respect this spec.
Do not invent new strategies or change rules unless explicitly requested.
	2.	Backend folder structure (recommended):
	•	backend/app/api/v1/ – FastAPI routes.
	•	backend/app/domain/ – feature structs, advisor, exits, LLM payloads, etc.
	•	backend/app/data/ – ORATS, Tradier, FRED, news clients.
	•	backend/app/db/ – SQLAlchemy models & session.
	•	backend/app/core/ – config, scheduler, market hours.
	•	backend/app/utils/ – logging, time utils.
	3.	Use Python 3.11, requirements.txt, type hints, black + ruff + mypy.
	4.	Do not pull greeks from Tradier. Use ORATS Strikes greeks.
	5.	Expose clear APIs:
	•	GET /advisor/trades
	•	GET /positions/open
	•	POST /positions/execute
	•	GET /settings, POST /settings
	•	GET /logs/recent
	•	POST /control/scan-toggle, POST /control/panic
	6.	Keep LLM prompts structured:
	•	Always send JSON in + expect JSON out.
	•	Include field_explanations to explain ORATS-derived fields to the models.
	7.	Everything must remain local, with .env for keys and no cloud deployment details.

⸻

End of spec.

