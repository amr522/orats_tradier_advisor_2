import asyncio
from time import perf_counter
from typing import Any, Dict, Optional

from app.api import deps
from app.core.config import Settings, get_settings


def _error_result(message: str) -> Dict[str, Any]:
    return {"ok": False, "latency_ms": None, "error": message}


async def _timed_call(coro) -> Dict[str, Any]:
    start = perf_counter()
    try:
        result = await coro
        latency_ms = int((perf_counter() - start) * 1000)

        # If an HTTP response, check status code
        status_code = getattr(result, "status_code", None)
        if status_code and status_code >= 400:
            return {
                "ok": False,
                "latency_ms": latency_ms,
                "error": f"HTTP {status_code}: {getattr(result, 'text', '')}",
            }

        return {"ok": True, "latency_ms": latency_ms, "error": None}
    except Exception as exc:  # noqa: BLE001 - return the error to caller
        return _error_result(str(exc))


async def _check_orats(client, api_key: Optional[str], timeout: float) -> Dict[str, Any]:
    if not api_key:
        return _error_result("Missing ORATS API key")
    if client is None:
        return _error_result("ORATS client not initialized")
    return await _timed_call(client.get_summaries("SPY", timeout=timeout))


async def _check_tradier(client, api_key: Optional[str], timeout: float) -> Dict[str, Any]:
    if not api_key:
        return _error_result("Missing Tradier API key")
    if client is None:
        return _error_result("Tradier client not initialized")
    return await _timed_call(client.get_underlying_quote("SPY", timeout=timeout))


async def _check_fred(client, api_key: Optional[str], timeout: float) -> Dict[str, Any]:
    if not api_key:
        return _error_result("Missing FRED API key")
    if client is None:
        return _error_result("FRED client not initialized")
    return await _timed_call(client.get_series_observations("DGS10", limit=1, timeout=timeout))


async def _check_news(client, api_key: Optional[str], timeout: float) -> Dict[str, Any]:
    if not api_key:
        return _error_result("Missing News API key")
    if client is None:
        return _error_result("News client not initialized")
    return await _timed_call(client.get_news_headlines("AAPL", num_articles=1, timeout=timeout))


async def _check_llm(llm_client, api_key: Optional[str], provider: str, timeout: float) -> Dict[str, Any]:
    if not api_key:
        return _error_result("Missing LLM API key")
    if llm_client is None:
        return _error_result("LLM client not initialized")

    model = llm_client.explanation_model or llm_client.exit_decision_model or llm_client.news_sentiment_model
    if not model:
        return _error_result("Missing LLM model name")

    if provider == "google":
        url = f"{llm_client.base_url}/models/{model}:generateContent"
        payload = {
            "contents": [{"parts": [{"text": "Return a short OK."}]}],
            "generationConfig": {"maxOutputTokens": 5},
        }
    else:
        url = f"{llm_client.base_url}/chat/completions"
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": "Respond with ok"}],
            "max_tokens": 5,
        }

    return await _timed_call(llm_client.client.post(url, json=payload, timeout=timeout))


async def _close_clients(clients: Dict[str, Any]) -> None:
    closers = []
    for client in clients.values():
        close_method = getattr(client, "close", None)
        if close_method:
            closers.append(close_method())
    if closers:
        await asyncio.gather(*closers, return_exceptions=True)


async def run_external_health_checks(settings: Optional[Settings] = None, timeout: float = 3.0) -> Dict[str, Any]:
    """
    Run lightweight health checks against external providers.
    Returns a dict keyed by provider name with ok/latency/error fields.
    """
    settings = settings or get_settings()
    clients = deps._build_clients(settings, client_timeout=timeout)

    try:
        results = {}
        try:
            results["orats"] = await _check_orats(clients.get("orats_client"), settings.orats_api_key, timeout)
        except Exception as exc:
            results["orats"] = _error_result(f"ORATS health check error: {exc}")

        try:
            results["tradier"] = await _check_tradier(clients.get("tradier_client"), settings.tradier_api_key, timeout)
        except Exception as exc:
            results["tradier"] = _error_result(f"Tradier health check error: {exc}")

        try:
            results["fred"] = await _check_fred(clients.get("fred_client"), settings.fred_api_key, timeout)
        except Exception as exc:
            results["fred"] = _error_result(f"FRED health check error: {exc}")

        try:
            results["news"] = await _check_news(clients.get("news_client"), settings.news_api_key, timeout)
        except Exception as exc:
            results["news"] = _error_result(f"News health check error: {exc}")

        try:
            results["llm"] = await _check_llm(clients.get("llm_client"), settings.llm_api_key, settings.llm_provider, timeout)
        except Exception as exc:
            results["llm"] = _error_result(f"LLM health check error: {exc}")

        return results
    finally:
        await _close_clients(clients)
