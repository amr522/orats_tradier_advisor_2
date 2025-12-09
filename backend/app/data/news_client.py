import httpx
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta


class NewsClient:
    """
    Client for news and social media feeds
    Used to gather headlines for LLM sentiment analysis
    """

    def __init__(self, news_api_key: Optional[str] = None, reddit_client_id: Optional[str] = None,
                 reddit_client_secret: Optional[str] = None, twitter_bearer_token: Optional[str] = None,
                 timeout: float = 30.0):
        self.news_api_key = news_api_key
        self.reddit_client_id = reddit_client_id
        self.reddit_client_secret = reddit_client_secret
        self.twitter_bearer_token = twitter_bearer_token

        # Setup clients for different sources
        self.news_client = None
        self.reddit_client = None
        self.twitter_client = None

        if news_api_key:
            self.news_client = httpx.AsyncClient(
                headers={"X-Api-Key": news_api_key},
                timeout=timeout
            )

        if twitter_bearer_token:
            self.twitter_client = httpx.AsyncClient(
                headers={"Authorization": f"Bearer {twitter_bearer_token}"},
                timeout=timeout
            )

    async def close(self):
        """Close all HTTP clients"""
        clients_to_close = [self.news_client, self.reddit_client, self.twitter_client]
        for client in clients_to_close:
            if client:
                await client.aclose()

    async def get_news_headlines(self, symbol: str, num_articles: int = 20, timeout: Optional[float] = None) -> List[Dict[str, Any]]:
        """
        Get news headlines for a specific symbol
        """
        headlines = []

        if self.news_client and self.news_api_key:
            try:
                # Search for news about the symbol
                params = {
                    "q": symbol,
                    "sortBy": "publishedAt",
                    "pageSize": num_articles,
                    "language": "en"
                }

                response = await self.news_client.get(
                    "https://newsapi.org/v2/everything", params=params, timeout=timeout or self.news_client.timeout
                )
                response.raise_for_status()

                data = response.json()
                articles = data.get("articles", [])

                for article in articles[:num_articles]:
                    headlines.append({
                        "source": "NewsAPI",
                        "title": article.get("title", ""),
                        "snippet": article.get("description", ""),
                        "url": article.get("url", ""),
                        "timestamp": article.get("publishedAt", ""),
                        "symbol": symbol
                    })
            except Exception as e:
                # Log error but continue
                print(f"Error fetching news headlines for {symbol}: {str(e)}")

        return headlines

    async def get_google_news(self, symbol: str, num_articles: int = 20, timeout: Optional[float] = None) -> List[Dict[str, Any]]:
        """
        Get news articles from Google News API for a specific symbol
        """
        if not self.news_api_key:
            return []

        try:
            # Use Google News API (NewsAPI.org implementation since Google doesn't have a direct news API)
            params = {
                "q": symbol,
                "apiKey": self.news_api_key,
                "sortBy": "publishedAt",
                "pageSize": num_articles,
                "language": "en",
                "from": (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')  # Last 24 hours
            }

            response = await self.news_client.get(
                "https://newsapi.org/v2/everything", params=params, timeout=timeout or self.news_client.timeout
            )
            response.raise_for_status()

            data = response.json()
            articles = data.get("articles", [])

            result = []
            for article in articles:
                result.append({
                    "source": article.get("source", {}).get("name", "Unknown"),
                    "title": article.get("title", ""),
                    "snippet": article.get("description", ""),
                    "url": article.get("url", ""),
                    "timestamp": article.get("publishedAt", ""),
                    "symbol": symbol
                })

            return result
        except Exception as e:
            # Log error but continue
            print(f"Error fetching Google News articles for {symbol}: {str(e)}")
            return []

    async def gather_headlines_for_symbol(self, symbol: str, is_index_or_etf: bool = False) -> List[Dict[str, Any]]:
        """
        Gather headlines from Google News for a symbol
        """
        all_headlines = []

        # Get news headlines from Google News API
        google_news_articles = await self.get_google_news(symbol)
        all_headlines.extend(google_news_articles)

        # Limit to recent headlines (last 24 hours)
        recent_headlines = []
        for headline in all_headlines:
            timestamp_str = headline.get("timestamp")
            if timestamp_str:
                try:
                    timestamp = datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
                    # Only include headlines from the last 24 hours
                    time_diff = datetime.now(timestamp.tzinfo) - timestamp
                    if time_diff.days <= 1:
                        recent_headlines.append(headline)
                except:
                    # If timestamp parsing fails, include the headline anyway
                    recent_headlines.append(headline)

        return recent_headlines

    async def gather_headlines_for_symbols(self, symbols: List[str],
                                         symbol_types: List[str]) -> Dict[str, List[Dict[str, Any]]]:
        """
        Gather headlines for multiple symbols
        """
        results = {}

        for symbol, symbol_type in zip(symbols, symbol_types):
            is_index_or_etf = symbol_type in ["INDEX", "ETF", "LEVERAGED_ETF"]
            headlines = await self.gather_headlines_for_symbol(symbol, is_index_or_etf)
            results[symbol] = headlines

        return results
