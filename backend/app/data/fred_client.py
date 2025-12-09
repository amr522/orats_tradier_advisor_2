import httpx
from typing import List, Dict, Any, Optional
from decimal import Decimal


class FREDClient:
    """
    Client for FRED (Federal Reserve Economic Data) API
    Used for daily macro snapshot (risk-on/off score, rates trend, yield curve)
    """

    def __init__(self, api_key: str, base_url: str = "https://api.stlouisfed.org", timeout: float = 30.0):
        self.api_key = api_key
        self.base_url = base_url
        self.client = httpx.AsyncClient(timeout=timeout)

    async def close(self):
        """Close the HTTP client"""
        await self.client.aclose()

    async def get_series_observations(self, series_id: str, limit: int = 1, timeout: Optional[float] = None) -> List[Dict[str, Any]]:
        """
        Get the latest observations for a FRED series
        """
        params = {
            "series_id": series_id,
            "api_key": self.api_key,
            "file_type": "json",
            "limit": limit,
            "sort_order": "desc"
        }

        response = await self.client.get(
            f"{self.base_url}/fred/series/observations", params=params, timeout=timeout or self.client.timeout
        )
        response.raise_for_status()
        data = response.json()
        return data.get("observations", [])

    async def get_multiple_series_latest(self, series_ids: List[str]) -> Dict[str, Any]:
        """
        Get the latest values for multiple FRED series at once
        """
        results = {}
        for series_id in series_ids:
            try:
                observations = await self.get_series_observations(series_id, limit=1)
                if observations:
                    latest_obs = observations[0]
                    results[series_id] = {
                        "date": latest_obs.get("date"),
                        "value": Decimal(latest_obs.get("value", 0))
                    }
                else:
                    results[series_id] = {"date": None, "value": Decimal("0")}
            except Exception as e:
                results[series_id] = {"date": None, "value": Decimal("0"), "error": str(e)}

        return results

    async def get_fred_macro_snapshot(self) -> Dict[str, Any]:
        """
        Get a comprehensive macro snapshot using multiple FRED series
        This combines various indicators to compute risk-on/off score, rates trend, and curve status
        """
        # Define relevant FRED series IDs
        series_ids = [
            "FEDFUNDS",      # Federal Funds Rate
            "DGS10",         # 10-Year Treasury Constant Maturity Rate
            "DGS2",          # 2-Year Treasury Constant Maturity Rate
            "T10Y2Y",        # 10-Year Treasury Constant Maturity Minus 2-Year Treasury Constant Maturity
            "VIXCLS",        # CBOE Volatility Index
            "TLT",           # iShares 20+ Year Treasury Bond ETF (as a proxy for long rates)
        ]

        # For risk-on/off score, also consider stock market related indicators
        stock_related_ids = [
            "SP500",         # S&P 500
            "NASDAQCOM",     # NASDAQ Composite Index
        ]

        all_series = series_ids + stock_related_ids
        data = await self.get_multiple_series_latest(all_series)

        # Calculate macro indicators
        risk_on_off_score = await self._calculate_risk_on_off_score(data)
        rates_trend_tag = await self._determine_rates_trend_tag(data)
        curve_tag = await self._determine_curve_tag(data)

        return {
            "risk_on_off_score": risk_on_off_score,
            "rates_trend_tag": rates_trend_tag,
            "curve_tag": curve_tag,
            "raw_data": data,
            "as_of_date": data.get("SP500", {}).get("date") or data.get("FEDFUNDS", {}).get("date")
        }

    async def _calculate_risk_on_off_score(self, data: Dict[str, Any]) -> Decimal:
        """
        Calculate a risk-on/off score (0-100) based on multiple indicators
        Higher score = more risk-on environment
        """
        score = Decimal("50")  # Neutral starting point

        # VIX (fear index): higher VIX = more risk-off
        vix_data = data.get("VIXCLS", {})
        if vix_data and vix_data.get("value", 0) > 0:
            # Invert VIX impact: lower VIX = higher risk-on score
            vix_score = max(Decimal("0"), min(Decimal("100"), Decimal("100") - vix_data["value"]))
            score = (score + vix_score) / 2

        # Stock market performance: positive = risk-on
        sp500_data = data.get("SP500", {})
        if sp500_data and sp500_data.get("value", 0) > 0:
            # This is level data, but we could compare to previous levels for trend
            # For now, we'll just acknowledge it's positive, which suggests risk-on
            score += Decimal("10")

        # Keep score within bounds
        score = max(Decimal("0"), min(Decimal("100"), score))

        return score

    async def _determine_rates_trend_tag(self, data: Dict[str, Any]) -> str:
        """
        Determine if rates trend is rising, falling, or flat
        """
        fed_funds_data = data.get("FEDFUNDS", {})
        if not fed_funds_data or fed_funds_data.get("value", 0) <= 0:
            return "flat"

        # For now, a simple approach based on the current level
        # In reality, you'd want to compare to previous values to determine trend
        fed_funds_rate = fed_funds_data["value"]

        # Compare to some historical reference points
        if fed_funds_rate > Decimal("4.0"):
            # High rates - potentially falling if near recent highs
            # For now, assume rising as rates have been increasing to get here
            return "rising"
        elif fed_funds_rate < Decimal("2.0"):
            # Low rates - potentially rising if near recent lows
            return "rising"  # Actually rising from low levels
        else:
            # Middle range - could be either direction
            return "flat"

    async def _determine_curve_tag(self, data: Dict[str, Any]) -> str:
        """
        Determine if the yield curve is normal, inverted, or flat
        """
        # Get 10Y and 2Y rates to determine curve shape
        dgs10_data = data.get("DGS10", {})
        dgs2_data = data.get("DGS2", {})

        if dgs10_data.get("value", 0) <= 0 or dgs2_data.get("value", 0) <= 0:
            return "flat"

        ten_year_rate = dgs10_data["value"]
        two_year_rate = dgs2_data["value"]
        spread = ten_year_rate - two_year_rate

        # Determine curve shape based on the spread
        if spread > Decimal("0.5"):  # Positive spread > 50 bps
            return "normal"
        elif spread < Decimal("-0.5"):  # Inverted spread > 50 bps
            return "inverted"
        else:  # Relatively flat spread
            return "flat"

    def parse_macro_data(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Parse raw FRED data into a structured format
        """
        return {
            "risk_on_off_score": raw_data.get("risk_on_off_score", Decimal("50")),
            "rates_trend_tag": raw_data.get("rates_trend_tag", "flat"),
            "curve_tag": raw_data.get("curve_tag", "normal"),
            "fed_funds_rate": raw_data.get("raw_data", {}).get("FEDFUNDS", {}).get("value", Decimal("0")),
            "ten_year_rate": raw_data.get("raw_data", {}).get("DGS10", {}).get("value", Decimal("0")),
            "two_year_rate": raw_data.get("raw_data", {}).get("DGS2", {}).get("value", Decimal("0")),
            "vix": raw_data.get("raw_data", {}).get("VIXCLS", {}).get("value", Decimal("0")),
            "as_of_date": raw_data.get("as_of_date")
        }
