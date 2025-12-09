import httpx
from typing import List, Dict, Any, Optional
from decimal import Decimal
from datetime import date


class TradierClient:
    """
    Client for Tradier API
    Used ONLY for underlying/option quotes and P&L tracking (NOT for greeks)
    """

    def __init__(self, api_key: str, base_url: str = "https://sandbox.tradier.com", env: str = "sandbox", timeout: float = 30.0):
        self.api_key = api_key
        self.base_url = base_url if env == "sandbox" else base_url.replace("sandbox", "api")
        self.env = env
        self.client = httpx.AsyncClient(
            headers={
                "Authorization": f"Bearer {api_key}",
                "Accept": "application/json"
            },
            timeout=timeout
        )

    async def close(self):
        """Close the HTTP client"""
        await self.client.aclose()

    async def get_underlying_quote(self, symbol: str, timeout: Optional[float] = None) -> Dict[str, Any]:
        """
        Fetch underlying stock/ETF quote
        """
        response = await self.client.get(
            f"{self.base_url}/v1/markets/quotes",
            params={"symbols": symbol, "greeks": "false"},
            timeout=timeout or self.client.timeout
        )
        response.raise_for_status()
        data = response.json()
        if data.get("quotes") and data["quotes"].get("quote"):
            return data["quotes"]["quote"]
        return {}

    async def get_option_chain(self, symbol: str, expiration: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Fetch option chain for a symbol
        """
        params = {"symbol": symbol, "greeks": "false"}
        if expiration:
            params["expiration"] = expiration

        response = await self.client.get(f"{self.base_url}/v1/markets/options/chains", params=params)
        response.raise_for_status()
        data = response.json()
        return data.get("options", {}).get("option", []) if data.get("options") else []

    async def get_option_quotes(self, symbols: List[str]) -> List[Dict[str, Any]]:
        """
        Fetch quotes for specific option symbols
        """
        symbols_str = ','.join(symbols)
        response = await self.client.get(f"{self.base_url}/v1/markets/quotes",
                                         params={"symbols": symbols_str, "greeks": "false"})
        response.raise_for_status()
        data = response.json()
        quotes = data.get("quotes", {}).get("quote", [])
        # Handle case where there's only a single quote (not returned as a list)
        if isinstance(quotes, dict):
            quotes = [quotes]
        return quotes

    async def get_expirations(self, symbol: str) -> List[str]:
        """
        Get available expiration dates for a symbol
        """
        response = await self.client.get(f"{self.base_url}/v1/markets/options/expirations",
                                         params={"symbol": symbol})
        response.raise_for_status()
        data = response.json()
        return data.get("expirations", {}).get("date", []) if data.get("expirations") else []

    async def get_historical_prices(self, symbol: str, interval: str = "daily",
                                   start: Optional[str] = None, end: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Get historical prices for a symbol
        """
        params = {"symbol": symbol, "interval": interval}
        if start:
            params["start"] = start
        if end:
            params["end"] = end

        response = await self.client.get(f"{self.base_url}/v1/markets/history", params=params)
        response.raise_for_status()
        data = response.json()
        return data.get("history", {}).get("day", []) if data.get("history") else []

    def parse_underlying_quote(self, quote_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Parse underlying quote data
        """
        return {
            "symbol": quote_data.get("symbol"),
            "bid": Decimal(str(quote_data.get("bid", 0))),
            "ask": Decimal(str(quote_data.get("ask", 0))),
            "last": Decimal(str(quote_data.get("last", 0))),
            "change": Decimal(str(quote_data.get("change", 0))),
            "change_percentage": Decimal(str(quote_data.get("change_percentage", 0))),
            "volume": quote_data.get("volume", 0),
            "open": Decimal(str(quote_data.get("open", 0))),
            "high": Decimal(str(quote_data.get("high", 0))),
            "low": Decimal(str(quote_data.get("low", 0))),
            "close": Decimal(str(quote_data.get("close", 0))),
            "prev_close": Decimal(str(quote_data.get("prev_close", 0)))
        }

    def parse_option_quote(self, quote_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Parse option quote data
        """
        return {
            "symbol": quote_data.get("symbol"),
            "description": quote_data.get("description"),
            "bid": Decimal(str(quote_data.get("bid", 0))),
            "ask": Decimal(str(quote_data.get("ask", 0))),
            "last": Decimal(str(quote_data.get("last", 0))),
            "change": Decimal(str(quote_data.get("change", 0))),
            "volume": quote_data.get("volume", 0),
            "open": Decimal(str(quote_data.get("open", 0))),
            "high": Decimal(str(quote_data.get("high", 0))),
            "low": Decimal(str(quote_data.get("low", 0))),
            "close": Decimal(str(quote_data.get("close", 0))),
            "strike": Decimal(str(quote_data.get("strike", 0))),
            "expiration_date": quote_data.get("expiration_date"),
            "option_type": quote_data.get("option_type"),
            "underlying": quote_data.get("underlying")
        }
