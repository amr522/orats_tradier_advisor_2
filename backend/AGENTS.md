# Repository Guidelines

## Project Structure & Modules
- `app/` contains the FastAPI app: `api/v1` routers, `core` config/logging, `data` external clients (ORATS, Tradier, FRED, news), `db` models & CRUD, `domain` trading logic, and `utils` shared helpers.
- `tests/` houses the pytest suite; fixtures live in `tests/conftest.py`.
- `alembic/` stores migration scripts configured by `alembic.ini`.
- `docs/` holds design notes; `scripts/seed_db.py` seeds local data; Docker assets sit in `Dockerfile` and `docker-compose*.yml`.

## Local Setup & Core Commands
- `python3 -m venv .venv && source .venv/bin/activate` — create/activate a local env (Python 3.11).
- `pip install -r requirements.txt` — install runtime and test dependencies.
- `uvicorn app.main:app --host 0.0.0.0 --port 8001` — start the API locally.
- `docker-compose up --build` — build and run services via Docker (uses `.env`).
- `alembic upgrade head` — apply latest DB migrations after modifying `app/db/models.py`.

## Coding Style & Naming
- Follow PEP 8, 4-space indentation, and type hints where practical.
- Use `snake_case` for functions/variables, `PascalCase` for classes, and descriptive names for routers/endpoints.
- Keep domain logic in `app/domain`, API layers thin, and external calls isolated in `app/data`.
- Store configuration in `app/core/config.py`; never hardcode secrets—load from `.env`.

## Testing Guidelines
- Tests use pytest/pytest-asyncio; in-memory SQLite fixtures live in `tests/conftest.py`.
- Run `pytest tests -v` for the suite or target files (e.g., `pytest tests/test_crud_symbols.py`).
- Name tests `test_*`, keep data deterministic, and add fixtures instead of network calls.
- When adding migrations or new services, include regression tests covering critical paths.

## Commit & PR Guidelines
- Write imperative, scoped commits (e.g., `feat(domain): cap conviction`); keep subjects under ~72 characters.
- PRs should summarize intent, list key changes, note new env vars/migrations, and paste test results.
- Update docs/README when APIs, configs, or run commands change; include screenshots or sample responses for API-facing work.

## Security & Configuration
- Required keys: ORATS, Tradier, FRED, LLM provider, News API, and PostgreSQL settings. Keep them in `.env` and out of VCS.
- Avoid logging secrets; scrub sensitive data in examples and tests.
- Default local port is 8001; adjust via `.env` when running multiple instances.
