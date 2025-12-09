Filename: docs/AI_WORKFLOW.md

# AI Workflow & Guardrails – orats-tradier-advisor

> This document tells AI code assistants **how to behave in this repo**.  
> Any AI tool (VS Code, Copilot, etc.) should follow these rules before generating or modifying code.

---

## 1. Before generating ANY code

Whenever an AI assistant is asked to write or modify code in this repo, it must:

1. Read (or re-read) these core docs:

   - `README.md`
   - `SYSTEM_SPEC_ORATS_TRADIER_ADVISOR.md`
   - `PIPELINE_ORATS_TRADIER_ADVISOR.md`
   - `docs/ARCH_BACKEND.md`
   - `docs/DB_SCHEMA.md`
   - `docs/API_SPEC.md`
   - `docs/LLM_CONTRACTS.md`

2. Treat them as **source of truth** for:
   - Trading logic
   - Pipelines
   - DB schema
   - API endpoints
   - LLM contracts

3. Ask itself:
   - “Does what I’m about to generate match these specs?”  
   - If not, fix the code to match the spec.

---

## 2. Project purpose (for AI tools)

- This project is an **options trading advisor**, not an auto-trader.
- It analyses ORATS, Tradier, macro (FRED), and news/sentiment with LLMs.
- It suggests high-probability **swing trades** and monitors **manually executed** positions.
- It must **not** place trades or integrate with broker order routes.

**If you are an AI tool:**

- Do **not** add any order execution functions.
- Do **not** integrate with APIs to send real orders.
- Everything is advisory and analytical.

---

## 3. Where to put logic (and where NOT to)

### 3.1 All strategy logic belongs in `backend/app/domain/`

- This includes:
  - ORATS feature processing
  - TA indicators
  - advisor (entry logic)
  - exit logic
  - scoring (advisor_component, conviction)
  - LLM payload definitions and mapping

**Allowed files for strategy logic:**

- `backend/app/domain/orats_raw.py`
- `backend/app/domain/features_structs.py`
- `backend/app/domain/features_ta.py`
- `backend/app/domain/features_orats.py`
- `backend/app/domain/advisor.py`
- `backend/app/domain/exits.py`
- `backend/app/domain/llm_payloads.py`
- `backend/app/domain/llm_mappers.py`
- `backend/app/domain/services/*.py` (orchestrating calls, not deep math)

### 3.2 Forbidden places for strategy logic

Do NOT put trading logic in:

- `backend/app/api/` (routes)
- `backend/app/data/` (ORATS/Tradier/FRED/news/LLM clients)
- `backend/app/db/` (models or CRUD)
- `frontend/` (React code)

Those layers should only:

- Parse HTTP requests
- Call domain services
- Persist/load data
- Render UI

---

## 4. Data sources: strict roles

### 4.1 ORATS

- **Single source of truth** for:
  - Option greeks
  - Implied volatility
  - Historical volatility
  - Skew & term structure
  - Earnings metrics
  - Liquidity & confidence

AI tools must:

- Use ORATS greeks (from `OratsStrikeRow`).
- Use ORATS IV/HV/earnings features as described in specs.
- **Not** compute greeks via Tradier or LLM.

### 4.2 Tradier

- Only for:
  - Underlying last/bid/ask
  - Option last/bid/ask
  - P&L calculations

AI tools must:

- Never use Tradier for greeks.
- Never try to calibrate IV/HV from Tradier quotes.

### 4.3 FRED

- Used to compute a **daily macro snapshot**:
  - `risk_on_off_score` (0–100)
  - `rates_trend_tag`: `"rising" | "falling" | "flat"`
  - `curve_tag`: `"normal" | "inverted" | "flat"`

AI tools must:

- Use this macro snapshot only as a **modifier** (e.g., risk-on/off bias).
- Not let macro override **all** symbol-level logic.

### 4.4 LLMs

LLMs are allowed to:

- Analyze news + sentiment.
- Choose exit actions from a pre-filtered set.
- Generate explanations.

LLMs are **not** allowed to:

- Price options.
- Compute greeks.
- Change hard risk rules (e.g., 7 DTE loss exit).
- Invent new exit actions.

---

## 5. LLM usage pattern

### 5.1 Only via `llm_client.py` + `domain.llm_payloads`

AI tools must:

- Define all payload types in `backend/app/domain/llm_payloads.py` using Pydantic.
- Use those types in `llm_client.py` to call external LLM APIs.
- Never build raw/inconsistent LLM payloads outside this pattern.

### 5.2 Contracts are fixed

LLM contracts are defined in:

- `docs/LLM_CONTRACTS.md`

AI tools must:

- Match these schemas exactly.
- Return and expect **JSON only**.
- Enforce `allowed_actions` for exit decisions.

### 5.3 LLMs as helpers

AI tools must design code so that:

- Python:
  - Applies hard rules first.
  - Pre-filters what’s allowed.
  - Uses LLM for **fine judgment**, not raw control.
- On LLM failure:
  - Python falls back to rule-based logic.
  - System logs and flags in UI that fallback was used.

---

## 6. Pipeline behavior: do not change it

The **correct, detailed pipeline** is defined in:

- `PIPELINE_ORATS_TRADIER_ADVISOR.md`

AI tools must **not** change:

- Scan schedule:
  - 15-min market scans during hours.
  - Hourly sentiment refresh during hours + at open + events.
  - Daily macro refresh.
- Entry logic:
  - Direction detection.
  - Vol regime + instrument choice.
  - POP and liquidity filters.
  - Conviction formula and quant-first rules.
  - Leveraged ETF restrictions and caps.
- Exit logic:
  - 50–70% TP zones.
  - Time/decay considerations.
  - 7 DTE loss rule.
  - Gap checks and urgent exits.

If changes are requested by the user:

- Update spec docs first.
- Then update code to match new spec.

---

## 7. Testing expectations

AI tools should generate tests that:

- Validate:
  - Feature building from ORATS + TA (`features_orats.py`).
  - Advisor decisions (`advisor.py`) under different scenarios.
  - Exit decisions (`exits.py`) with mock LLM responses.
- Assume DB schema in `docs/DB_SCHEMA.md` is correct.

Tests must **not** rewrite business rules; they must assert that code adheres to the existing rules.

---

## 8. Error handling & logging

AI tools should:

- Log:
  - ORATS/Tradier/FRED API failures.
  - LLM timeouts or malformed responses.
  - Scheduler errors.
- Use the `logs` table for:
  - Error and warning events that matter to the user.
- Use `llm_calls` (if implemented) for:
  - Debugging LLM behavior.

In all cases:

- Fail **safe**:
  - If ORATS or Tradier is missing, no new recommendations.
  - If sentiment is missing, no new recommendations for that symbol.
  - If exit LLM fails, fallback to rule-based exits.

---

## 9. Frontend guidance

AI tools generating frontend code must:

- Use **React + TypeScript**.
- Use:
  - Dark mode by default (trading dashboard style).
  - A modern component library (e.g., MUI).
  - Recharts (or similar) for charts.

The UI must:

- Reflect exactly the backend contracts from `docs/API_SPEC.md`.
- Not invent new endpoints or fields without updating this spec.

---

## 10. If in doubt

If an AI tool encounters ambiguity:

1. Prefer the behavior already documented in:
   - `SYSTEM_SPEC_ORATS_TRADIER_ADVISOR.md`
   - `PIPELINE_ORATS_TRADIER_ADVISOR.md`
2. If still unclear:
   - Implement the **safest, most conservative** option:
     - Fewer trades rather than more.
     - More exits rather than fewer in high-risk situations.
   - Add comments where human review is recommended.

This file is the behavioral contract for AI tools.  
Code generation should always aim to **implement** the specs, not reinterpret them.