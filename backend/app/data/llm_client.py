import httpx
import json
from typing import Optional, Dict, Any, List
from app.domain.llm_payloads import (
    NewsSentimentRequest,
    NewsSentimentResponse,
    ExitDecisionRequest,
    ExitDecisionResponse,
    TradeExplanationRequest,
    TradeExplanationResponse
)


class LLMClient:
    """
    Client for LLM calls (news sentiment, exit decisions, explanations)
    """
    
    def __init__(
        self,
        provider: str = "deepseek",  # Can be "deepseek", "openai", "google", etc.
        api_key: str = "",
        base_url: Optional[str] = None,
        news_sentiment_model: str = "deepseek-reasoner",
        exit_decision_model: str = "deepseek-reasoner", 
        explanation_model: str = "deepseek-chat",
        temperature: float = 0.1,
        timeout: float = 60.0
    ):
        self.provider = provider
        self.api_key = api_key
        self.base_url = base_url or self._get_default_base_url(provider)
        self.news_sentiment_model = news_sentiment_model
        self.exit_decision_model = exit_decision_model
        self.explanation_model = explanation_model
        self.temperature = temperature
        
        self.client = httpx.AsyncClient(
            headers=self._get_headers(),
            timeout=timeout
        )
    
    def _get_default_base_url(self, provider: str) -> str:
        """Get default base URL based on provider"""
        urls = {
            "openai": "https://api.openai.com/v1",
            "deepseek": "https://api.deepseek.com",
            "google": "https://generativelanguage.googleapis.com/v1beta"
        }
        return urls.get(provider, "https://api.openai.com/v1")
    
    def _get_headers(self) -> Dict[str, str]:
        """Get request headers based on provider"""
        if self.provider == "google":
            return {
                "Content-Type": "application/json",
                "x-goog-api-key": self.api_key
            }
        else:
            return {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}"
            }
    
    async def close(self):
        """Close the HTTP client"""
        await self.client.aclose()
    
    async def _make_request(self, url: str, payload: Dict[str, Any],
                           response_model: Any,
                           allowed_actions: Optional[List[Any]] = None,
                           timeout: Optional[float] = None) -> Any:
        """Make a request to the LLM provider and parse the response"""
        try:
            response = await self.client.post(url, json=payload, timeout=timeout or self.client.timeout)
            response.raise_for_status()

            response_data = response.json()

            # Extract content based on provider
            if self.provider in ["openai", "deepseek"]:
                content = response_data["choices"][0]["message"]["content"]
            elif self.provider == "google":
                content = response_data["candidates"][0]["content"]["parts"][0]["text"]
            else:
                content = response_data["choices"][0]["message"]["content"]

            # Parse the JSON response from the LLM
            parsed_response = json.loads(content)

            # If this is an exit decision request, validate chosen_action is in allowed_actions
            if allowed_actions and 'chosen_action' in parsed_response:
                chosen_action = parsed_response['chosen_action']
                if chosen_action not in [action.value if hasattr(action, 'value') else action for action in allowed_actions]:
                    raise Exception(f"LLM chose action '{chosen_action}' which is not in allowed actions: {allowed_actions}")

            # Convert to the appropriate response model
            return response_model(**parsed_response)

        except httpx.HTTPStatusError as e:
            raise Exception(f"LLM API error: {e.response.status_code} - {e.response.text}")
        except json.JSONDecodeError as e:
            raise Exception(f"Failed to parse LLM response as JSON: {str(e)}")
        except KeyError as e:
            raise Exception(f"Missing key in LLM response: {str(e)}")
        except Exception as e:
            raise Exception(f"Error calling LLM: {str(e)}")
    
    async def fetch_news_sentiment(self, request: NewsSentimentRequest) -> NewsSentimentResponse:
        """Call LLM for news sentiment analysis"""
        headlines_text = "\\n".join([
            f"- {hl.source}: {hl.title} - {hl.snippet}" 
            for hl in request.headlines
        ])
        
        if self.provider in ["openai", "deepseek"]:
            url = f"{self.base_url}/chat/completions"
            payload = {
                "model": self.news_sentiment_model,
                "messages": [
                    {"role": "system", "content": "You are a financial sentiment analysis expert. Respond only with valid JSON that matches the provided schema. Do not include any additional text."},
                    {"role": "user", "content": f"""
You are a financial sentiment analysis expert. Analyze the following news headlines and articles for the symbol {request.symbol}, in the context of the provided market data.

Price Context:
- Last price: {request.price_context.last_price}
- 1D change: {request.price_context.change_1d_pct}%
- 5D change: {request.price_context.change_5d_pct}%
- 1M change: {request.price_context.change_1m_pct}%

ORATS Context (simplified for understanding):
- IV 30D: {request.orats_context.volatility_regime.get('iv_30d', 'N/A')}
- IV/HV Ratio: {request.orats_context.volatility_regime.get('iv_hv_ratio', 'N/A')}
- IV Percentile (1Y): {request.orats_context.volatility_regime.get('iv_percentile_1y', 'N/A')}
- Trend: {request.orats_context.trend.get('trend_regime_tag', 'N/A')}
- Earnings: {request.orats_context.earnings.get('earnings_risk_tag', 'N/A')}

Macro Context:
- Risk-on/off score: {request.macro_summary.get('risk_on_off_score', 'N/A')}

Recent sentiment history: {request.recent_sentiment_history}

News Headlines:
{headlines_text}

Respond with a single JSON object matching this schema:
{{
  "symbol": "{request.symbol}",
  "sentiment_score": 0-100,
  "tone_tag": "very_bearish|bearish|neutral|bullish|very_bullish",
  "summary_bullets": ["string"],
  "risk_flags": ["string"]
}}

Guidelines:
- Sentiment score 0-100 (0 = very bearish, 100 = very bullish)
- Use tone_tag to categorize the sentiment
- Summary bullets should capture key points from the news
- Risk flags should highlight any concerns
"""}
                ],
                "temperature": self.temperature,
                "response_format": {"type": "json_object"}
            }
        elif self.provider == "google":
            url = f"{self.base_url}/models/{self.news_sentiment_model}:generateContent"
            payload = {
                "contents": [{
                    "parts": [{
                        "text": f"""
Respond only with valid JSON that matches the provided schema. Do not include any additional text.

You are a financial sentiment analysis expert. Analyze the following news headlines and articles for the symbol {request.symbol}, in the context of the provided market data.

Price Context:
- Last price: {request.price_context.last_price}
- 1D change: {request.price_context.change_1d_pct}%
- 5D change: {request.price_context.change_5d_pct}%
- 1M change: {request.price_context.change_1m_pct}%

ORATS Context (simplified for understanding):
- IV 30D: {request.orats_context.volatility_regime.get('iv_30d', 'N/A')}
- IV/HV Ratio: {request.orats_context.volatility_regime.get('iv_hv_ratio', 'N/A')}
- IV Percentile (1Y): {request.orats_context.volatility_regime.get('iv_percentile_1y', 'N/A')}
- Trend: {request.orats_context.trend.get('trend_regime_tag', 'N/A')}
- Earnings: {request.orats_context.earnings.get('earnings_risk_tag', 'N/A')}

Macro Context:
- Risk-on/off score: {request.macro_summary.get('risk_on_off_score', 'N/A')}

Recent sentiment history: {request.recent_sentiment_history}

News Headlines:
{headlines_text}

Respond with a single JSON object matching this schema:
{{
  "symbol": "{request.symbol}",
  "sentiment_score": 0-100,
  "tone_tag": "very_bearish|bearish|neutral|bullish|very_bullish",
  "summary_bullets": ["string"],
  "risk_flags": ["string"]
}}

Guidelines:
- Sentiment score 0-100 (0 = very bearish, 100 = very bullish)
- Use tone_tag to categorize the sentiment
- Summary bullets should capture key points from the news
- Risk flags should highlight any concerns
"""
                    }]
                }],
                "generationConfig": {
                    "temperature": self.temperature,
                    "responseMimeType": "application/json"
                }
            }
        
        return await self._make_request(url, payload, NewsSentimentResponse, allowed_actions=None)
    
    async def decide_exit(self, request: ExitDecisionRequest) -> ExitDecisionResponse:
        """Call LLM for exit decision"""
        if self.provider in ["openai", "deepseek"]:
            url = f"{self.base_url}/chat/completions"
            payload = {
                "model": self.exit_decision_model,
                "messages": [
                    {"role": "system", "content": "You are an options trading exit decision expert. Respond only with valid JSON that matches the provided schema. Do not include any additional text. Choose exactly one action from the allowed actions list."},
                    {"role": "user", "content": f"""
You are an options trading exit decision expert. Based on the current market conditions and trade performance, select the best action from the allowed actions.

Symbol: {request.symbol}
Strategy: {request.strategy_type}

Entry State:
- Conviction at entry: {request.entry_state.conviction_entry}
- Advisor component at entry: {request.entry_state.advisor_component_entry}
- Sentiment score at entry: {request.entry_state.sentiment_score_entry}
- Macro score at entry: {request.entry_state.macro_score_entry}
- Entry price: {request.entry_state.entry_price}
- Entry DTE: {request.entry_state.entry_dte}
- Entry timestamp: {request.entry_state.entry_timestamp}

Current State:
- Current conviction: {request.current_state.conviction_now}
- Current advisor component: {request.current_state.advisor_component_now}
- Current sentiment score: {request.current_state.sentiment_score_now}
- Current macro score: {request.current_state.macro_score_now}
- Current price: {request.current_state.current_price}
- P&L %: {request.current_state.pnl_pct}%
- Current DTE: {request.current_state.dte_now}
- Gap move: {"Yes" if request.current_state.is_gap_move else "No"}

Risk Flags:
- Near earnings window: {"Yes" if request.risk_flags.near_earnings_window else "No"}
- Macro shift against: {"Yes" if request.risk_flags.macro_shift_against else "No"}
- Vol regime changed: {request.risk_flags.vol_regime_changed}
- Overextended price move: {"Yes" if request.risk_flags.overextended_price_move else "No"}
- Within 7 DTE and loss: {"Yes" if request.risk_flags.within_7_dte_and_loss else "No"}
- Leveraged ETF: {"Yes" if request.risk_flags.leveraged_etf else "No"}

Allowed Actions: {request.allowed_actions}

Respond with a single JSON object matching this schema:
{{
  "symbol": "{request.symbol}",
  "chosen_action": "EXIT_NOW|HOLD|REDUCE_SIZE|AVERAGE_DOWN_ONCE",
  "reason": "string"
}}

Guidelines:
- Choose EXACTLY one action from allowed_actions
- Do not create new actions not in the allowed list
- Provide a clear reason for your choice
"""}
                ],
                "temperature": self.temperature,
                "response_format": {"type": "json_object"}
            }
        elif self.provider == "google":
            url = f"{self.base_url}/models/{self.exit_decision_model}:generateContent"
            payload = {
                "contents": [{
                    "parts": [{
                        "text": f"""
Respond only with valid JSON that matches the provided schema. Do not include any additional text. Choose exactly one action from the allowed actions list.

You are an options trading exit decision expert. Based on the current market conditions and trade performance, select the best action from the allowed actions.

Symbol: {request.symbol}
Strategy: {request.strategy_type}

Entry State:
- Conviction at entry: {request.entry_state.conviction_entry}
- Advisor component at entry: {request.entry_state.advisor_component_entry}
- Sentiment score at entry: {request.entry_state.sentiment_score_entry}
- Macro score at entry: {request.entry_state.macro_score_entry}
- Entry price: {request.entry_state.entry_price}
- Entry DTE: {request.entry_state.entry_dte}
- Entry timestamp: {request.entry_state.entry_timestamp}

Current State:
- Current conviction: {request.current_state.conviction_now}
- Current advisor component: {request.current_state.advisor_component_now}
- Current sentiment score: {request.current_state.sentiment_score_now}
- Current macro score: {request.current_state.macro_score_now}
- Current price: {request.current_state.current_price}
- P&L %: {request.current_state.pnl_pct}%
- Current DTE: {request.current_state.dte_now}
- Gap move: {"Yes" if request.current_state.is_gap_move else "No"}

Risk Flags:
- Near earnings window: {"Yes" if request.risk_flags.near_earnings_window else "No"}
- Macro shift against: {"Yes" if request.risk_flags.macro_shift_against else "No"}
- Vol regime changed: {request.risk_flags.vol_regime_changed}
- Overextended price move: {"Yes" if request.risk_flags.overextended_price_move else "No"}
- Within 7 DTE and loss: {"Yes" if request.risk_flags.within_7_dte_and_loss else "No"}
- Leveraged ETF: {"Yes" if request.risk_flags.leveraged_etf else "No"}

Allowed Actions: {request.allowed_actions}

Respond with a single JSON object matching this schema:
{{
  "symbol": "{request.symbol}",
  "chosen_action": "EXIT_NOW|HOLD|REDUCE_SIZE|AVERAGE_DOWN_ONCE",
  "reason": "string"
}}

Guidelines:
- Choose EXACTLY one action from allowed_actions
- Do not create new actions not in the allowed list
- Provide a clear reason for your choice
"""
                    }]
                }],
                "generationConfig": {
                    "temperature": self.temperature,
                    "responseMimeType": "application/json"
                }
            }
        
        return await self._make_request(url, payload, ExitDecisionResponse, allowed_actions=request.allowed_actions)
    
    async def explain_trade(self, request: TradeExplanationRequest) -> TradeExplanationResponse:
        """Call LLM for trade explanation"""
        if self.provider in ["openai", "deepseek"]:
            url = f"{self.base_url}/chat/completions"
            payload = {
                "model": self.explanation_model,
                "messages": [
                    {"role": "system", "content": "You are an options trading strategy explanation expert. Respond only with valid JSON that matches the provided schema. Do not include any additional text."},
                    {"role": "user", "content": f"""
You are an options trading strategy explanation expert. Explain why this trade makes sense based on the provided context.

Symbol: {request.symbol}
Strategy: {request.strategy_type}
Direction: {request.direction}

Trade Details:
- Expiration: {request.candidate_trade.expiry_date}
- DTE: {request.candidate_trade.dte}
- Short strike: {request.candidate_trade.short_strike}
- Long strike: {request.candidate_trade.long_strike}
- Option side: {request.candidate_trade.option_side}
- Entry debit/credit: {request.candidate_trade.entry_debit_credit}
- Is credit: {request.candidate_trade.is_credit}
- Max profit: {request.candidate_trade.max_profit}
- Max loss: {request.candidate_trade.max_loss}
- Est POP: {request.candidate_trade.est_pop}

Feature Context:
- Advisor component: {request.candidate_trade.advisor_component}
- Overall conviction: {request.candidate_trade.conviction}

Key Features:
{json.dumps(request.feature_bundle, indent=2)}

Respond with a single JSON object matching this schema:
{{
  "symbol": "{request.symbol}",
  "strategy_type": "{request.strategy_type.value}",
  "short_paragraph": "string",
  "bullet_points": ["string"]
}}

Guidelines:
- Provide a 2-4 sentence paragraph explaining the trade rationale
- Include 3-5 bullet points highlighting key supporting factors
- Focus on trend, volatility, earnings risk, liquidity, and macro conditions
"""}
                ],
                "temperature": self.temperature,
                "response_format": {"type": "json_object"}
            }
        elif self.provider == "google":
            url = f"{self.base_url}/models/{self.explanation_model}:generateContent"
            payload = {
                "contents": [{
                    "parts": [{
                        "text": f"""
Respond only with valid JSON that matches the provided schema. Do not include any additional text.

You are an options trading strategy explanation expert. Explain why this trade makes sense based on the provided context.

Symbol: {request.symbol}
Strategy: {request.strategy_type}
Direction: {request.direction}

Trade Details:
- Expiration: {request.candidate_trade.expiry_date}
- DTE: {request.candidate_trade.dte}
- Short strike: {request.candidate_trade.short_strike}
- Long strike: {request.candidate_trade.long_strike}
- Option side: {request.candidate_trade.option_side}
- Entry debit/credit: {request.candidate_trade.entry_debit_credit}
- Is credit: {request.candidate_trade.is_credit}
- Max profit: {request.candidate_trade.max_profit}
- Max loss: {request.candidate_trade.max_loss}
- Est POP: {request.candidate_trade.est_pop}

Feature Context:
- Advisor component: {request.candidate_trade.advisor_component}
- Overall conviction: {request.candidate_trade.conviction}

Key Features:
{json.dumps(request.feature_bundle, indent=2)}

Respond with a single JSON object matching this schema:
{{
  "symbol": "{request.symbol}",
  "strategy_type": "{request.strategy_type.value}",
  "short_paragraph": "string",
  "bullet_points": ["string"]
}}

Guidelines:
- Provide a 2-4 sentence paragraph explaining the trade rationale
- Include 3-5 bullet points highlighting key supporting factors
- Focus on trend, volatility, earnings risk, liquidity, and macro conditions
"""
                    }]
                }],
                "generationConfig": {
                    "temperature": self.temperature,
                    "responseMimeType": "application/json"
                }
            }
        
        return await self._make_request(url, payload, TradeExplanationResponse, allowed_actions=None)
