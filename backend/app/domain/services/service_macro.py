from typing import Dict, Optional
from datetime import date, datetime
from decimal import Decimal
from app.db.models import MacroSnapshot
from app.db.crud.crud_macro import create_macro_snapshot, get_macro_snapshot_by_date
from app.utils.enums import RateTrendTag, CurveTag


class MacroService:
    """
    Service for daily macro refresh from FRED
    - Calls fred_client to get FRED series
    - Computes 'risk-on/off score' (0-100)
    - Computes rates_trend_tag and curve_tag
    - Persists MacroSnapshot in DB
    """

    def __init__(self,
                 db_session,
                 fred_client):
        self.db = db_session
        self.fred_client = fred_client

    async def refresh_daily_macro(self) -> MacroSnapshot:
        """
        Refresh the daily macro snapshot
        """
        try:
            # Get macro data from FRED
            macro_data = await self.fred_client.get_fred_macro_snapshot()

            # Extract values from the response
            risk_on_off_score = macro_data["risk_on_off_score"]
            rates_trend_tag = macro_data["rates_trend_tag"]
            curve_tag = macro_data["curve_tag"]
            raw_data = macro_data["raw_data"]
            as_of_date = date.today()  # Use today's date for the snapshot

            # Check if a macro snapshot already exists for today
            existing_snapshot = get_macro_snapshot_by_date(self.db, as_of_date)
            if existing_snapshot:
                # Don't overwrite - maybe we want to return the existing one
                return existing_snapshot

            # Create a new macro snapshot
            macro_snapshot = create_macro_snapshot(
                db=self.db,
                as_of_date=as_of_date,
                risk_on_off_score=float(risk_on_off_score),
                rates_trend_tag=rates_trend_tag,
                curve_tag=curve_tag,
                raw_payload=raw_data
            )

            return macro_snapshot

        except Exception as e:
            print(f"Error refreshing daily macro: {str(e)}")
            # Log the error appropriately
            raise e

    def calculate_risk_on_off_score(self, data: Dict) -> Decimal:
        """
        Calculate the risk-on/off score based on various FRED series
        This is a simplified implementation; the actual logic may be more complex
        """
        # Example calculation using different indicators
        # In reality, this would look at multiple indicators together

        # Factors that contribute to risk-on environment
        stock_positive = 0
        if "SP500" in data:
            # If we have positive momentum in SP500, contributes to risk-on
            sp500_data = data["SP500"]
            stock_positive = 10  # Placeholder value

        # Factors that contribute to risk-off environment
        volatility_high = 0
        if "VIXCLS" in data:
            # High VIX contributes to risk-off
            vix_data = data["VIXCLS"]
            if vix_data.get("value", 0) > 20:
                volatility_high = -10  # Placeholder value

        # Calculate score
        base_score = 50  # Neutral starting point
        score = base_score + stock_positive + volatility_high
        score = max(0, min(100, score))  # Clamp between 0 and 100

        return Decimal(str(score))

    def determine_rates_trend_tag(self, data: Dict) -> str:
        """
        Determine the rates trend tag: 'rising', 'falling', or 'flat'
        """
        fed_funds_rate_prev = 0
        fed_funds_rate_curr = 0

        if "FEDFUNDS" in data:
            fed_funds_data = data["FEDFUNDS"]
            fed_funds_rate_curr = fed_funds_data.get("value", 0)
            # Need previous value for comparison (simplified)
            # In real implementation, you'd compare to the previous day/month's value
            # For now, we'll use the logic from the FRED client
            if fed_funds_rate_curr > 4.0:
                return "rising"
            elif fed_funds_rate_curr < 2.0:
                return "falling"
            else:
                return "flat"

        return "flat"  # Default

    def determine_curve_tag(self, data: Dict) -> str:
        """
        Determine the yield curve tag: 'normal', 'inverted', or 'flat'
        """
        ten_year_rate = 0
        two_year_rate = 0

        if "DGS10" in data:
            ten_year_data = data["DGS10"]
            ten_year_rate = ten_year_data.get("value", 0)

        if "DGS2" in data:
            two_year_data = data["DGS2"]
            two_year_rate = two_year_data.get("value", 0)

        spread = ten_year_rate - two_year_rate

        if spread > 0.5:
            return "normal"
        elif spread < -0.5:
            return "inverted"
        else:
            return "flat"