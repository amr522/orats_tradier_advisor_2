from typing import List, Dict, Optional
from datetime import datetime
from decimal import Decimal
from app.db.models import Symbol, SentimentSnapshot
from app.db.crud.crud_sentiment import create_sentiment_snapshot, get_latest_sentiment_for_symbol
from app.db.crud.crud_symbols import get_active_symbols
from app.domain.llm_payloads import NewsSentimentRequest, NewsSentimentResponse
from app.domain.llm_mappers import map_features_to_llm_context
from app.utils.enums import ToneTag


class SentimentService:
    """
    Service for sentiment refresh jobs
    - Gathers headlines via news_client
    - Builds NewsSentimentRequest
    - Calls LLM and persists results
    """

    def __init__(self,
                 db_session,
                 orats_client,
                 tradier_client,
                 fred_client,
                 news_client,
                 llm_client,
                 features_orats_module,
                 advisor_module,
                 features_ta_module,
                 llm_mappers_module):
        self.db = db_session
        self.orats_client = orats_client
        self.tradier_client = tradier_client
        self.fred_client = fred_client
        self.news_client = news_client
        self.llm_client = llm_client
        self.features_orats = features_orats_module
        self.advisor_module = advisor_module
        self.features_ta = features_ta_module
        self.llm_mappers = llm_mappers_module

    async def refresh_sentiment_for_universe(self) -> Dict[str, SentimentSnapshot]:
        """
        Refresh sentiment for all symbols in the universe
        """
        results = {}

        # Get active symbols
        symbols = get_active_symbols(self.db)

        for symbol in symbols:
            try:
                sentiment_snapshot = await self.refresh_sentiment_for_symbol(symbol.ticker)
                results[symbol.ticker] = sentiment_snapshot
            except Exception as e:
                print(f"Error refreshing sentiment for {symbol.ticker}: {str(e)}")
                # Store error in logs
                continue

        return results

    async def refresh_sentiment_for_symbol(self, symbol: str) -> Optional[SentimentSnapshot]:
        """
        Refresh sentiment for a specific symbol
        """
        # Get current market data
        underlying_quote = await self.tradier_client.get_underlying_quote(symbol)

        # Get ORATS data for feature context
        orats_data = await self.orats_client.fetch_orats_data(symbol)
        cores_data = orats_data.get("cores", [{}])[0] if orats_data.get("cores") else {}
        summaries_data = orats_data.get("summaries", [{}])[0] if orats_data.get("summaries") else {}

        # Parse ORATS data
        orats_core = self.orats_client.parse_core_snapshot(cores_data) if cores_data else None
        orats_summary = self.orats_client.parse_summary_snapshot(summaries_data) if summaries_data else None

        # Fetch price history for TA calculations
        hist_prices = await self.tradier_client.get_historical_prices(symbol, interval="daily", start="2024-01-01")

        # Convert to DataFrame format for TA functions (simplified)
        price_df = {
            "date": [item.get("date") for item in hist_prices],
            "open": [item.get("open", 0) for item in hist_prices],
            "high": [item.get("high", 0) for item in hist_prices],
            "low": [item.get("low", 0) for item in hist_prices],
            "close": [item.get("close", 0) for item in hist_prices],
            "volume": [item.get("volume", 0) for item in hist_prices]
        }

        # Build TA outputs
        ta_outputs = self.features_ta.build_ta_outputs(symbol, price_df)

        # Build feature bundle from ORATS + TA + macro
        macro_snapshot = {}  # Would come from macro service
        feature_bundle = self.features_orats.build_symbol_feature_bundle(
            symbol=symbol,
            orats_core=orats_core,
            orats_summary=orats_summary,
            ta_outputs=ta_outputs,
            macro_snapshot=macro_snapshot
        )

        # Gather headlines for the symbol using Google News
        is_index_or_etf = symbol in ["SPY", "QQQ", "TQQQ", "SQQQ", "SPXL"]  # Simplified check
        headlines = await self.news_client.gather_headlines_for_symbol(symbol, is_index_or_etf)

        # Get recent sentiment history (last 3 scores)
        recent_sentiment_history = await self.get_recent_sentiment_history(symbol, limit=3)

        # Build price context
        current_price = Decimal(str(underlying_quote.get('last', 0)))
        change_1d_pct = Decimal(str(underlying_quote.get('change_percentage', 0)))

        # Calculate 5d and 1m changes (simplified - in real implementation you'd get historical data)
        change_5d_pct = Decimal('0.0')  # Placeholder
        change_1m_pct = Decimal('0.0')  # Placeholder

        from app.domain.llm_payloads import PriceContext
        price_context = PriceContext(
            last_price=current_price,
            change_1d_pct=change_1d_pct,
            change_5d_pct=change_5d_pct,
            change_1m_pct=change_1m_pct
        )

        # Build ORATS context for LLM
        orats_context = self.llm_mappers.map_features_to_llm_context(feature_bundle)

        # Create macro summary (would come from macro service)
        macro_summary = {
            "risk_on_off_score": 50.0  # Default placeholder, would come from macro service
        }

        # Build request
        from app.domain.llm_payloads import NewsSentimentRequest, HeadlineItem

        headline_items = []
        for headline in headlines:
            hl_item = HeadlineItem(
                source=headline.get('source', 'unknown'),
                title=headline.get('title', ''),
                snippet=headline.get('snippet', ''),
                url=headline.get('url', ''),
                timestamp=datetime.fromisoformat(headline.get('timestamp', datetime.now().isoformat()))
            )
            headline_items.append(hl_item)

        request = NewsSentimentRequest(
            symbol=symbol,
            is_index_or_etf=is_index_or_etf,
            price_context=price_context,
            orats_context=orats_context,
            macro_summary=macro_summary,
            headlines=headline_items,
            recent_sentiment_history=recent_sentiment_history
        )

        # Call LLM for sentiment analysis
        response: NewsSentimentResponse = await self.llm_client.fetch_news_sentiment(request)

        # Get symbol ID from DB
        symbol_record = next((s for s in get_active_symbols(self.db) if s.ticker == symbol), None)
        if not symbol_record:
            return None

        # Create sentiment snapshot in DB
        sentiment_snapshot = create_sentiment_snapshot(
            db=self.db,
            symbol_id=symbol_record.id,
            as_of_time=datetime.utcnow(),
            sentiment_score=response.sentiment_score,
            tone_tag=ToneTag(response.tone_tag),
            summary_bullets=response.summary_bullets,
            risk_flags=response.risk_flags,
            source_model="deepseek-reasoner",  # Would come from configuration
            raw_request=request.dict(),  # Store for debugging
            raw_response=response.dict()  # Store for debugging
        )

        return sentiment_snapshot

    async def get_recent_sentiment_history(self, symbol: str, limit: int = 5) -> List[Decimal]:
        """
        Get recent sentiment history for a symbol (for the LLM prompt)
        """
        # Get the latest sentiment records from DB for this symbol
        latest_sentiments = get_latest_sentiment_for_symbol(self.db, symbol)

        # In a full implementation, you would fetch multiple records, but for now:
        # This is a simplified placeholder - in real implementation you'd fetch multiple recent records
        return [Decimal('50.0')] * limit  # Placeholder values