ORATS LIVE DATA API ENDPOINTS - REFERENCE
Base URL:
https://api.orats.io/datav2/live/

Live Strikes & Expirations
Live Strikes

GET https://api.orats.io/datav2/live/strikes?ticker=AAPL&token=YOUR_TOKEN
Live Strikes by Expiry

GET https://api.orats.io/datav2/live/strikes/monthly?ticker=AAPL&expiry=2025-12-19,2026-01-16&token=YOUR_TOKEN
Live Strikes by OPRA

GET https://api.orats.io/datav2/live/strikes/options?tickers=AAPL  251219C00160000,AAPL  251219P00160000&token=YOUR_TOKEN
Live Expirations

GET https://api.orats.io/datav2/live/expirations?ticker=AAPL&token=YOUR_TOKEN
GET https://api.orats.io/datav2/live/expirations?ticker=AAPL&include=true&token=YOUR_TOKEN
Live Monies
Live Implied Monies

GET https://api.orats.io/datav2/live/monies/implied?ticker=AAPL&token=YOUR_TOKEN
Live Forecast Monies

GET https://api.orats.io/datav2/live/monies/forecast?ticker=AAPL&token=YOUR_TOKEN
Live Summaries
Live Summaries (Single Ticker)

GET https://api.orats.io/datav2/live/summaries?ticker=AAPL&token=YOUR_TOKEN
Live Summaries (All Tickers)

GET https://api.orats.io/datav2/live/summaries?token=YOUR_TOKEN
LIVE INTRADAY API ENDPOINTS (1-Minute Data)
Base URL:
https://api.orats.io/datav2/live/one-minute/

Current (Latest Minute)
Live 1-Min Strikes Chain

GET https://api.orats.io/datav2/live/one-minute/strikes/chain?ticker=AAPL&token=YOUR_TOKEN
Live 1-Min Strikes by OPRA

GET https://api.orats.io/datav2/live/one-minute/strikes/option?ticker=AAPL251219C00160000&token=YOUR_TOKEN
Live 1-Min Implied Monies

GET https://api.orats.io/datav2/live/one-minute/monies/implied?ticker=AAPL&token=YOUR_TOKEN
Live 1-Min Summaries (Single Ticker)

GET https://api.orats.io/datav2/live/one-minute/summaries?ticker=AAPL&token=YOUR_TOKEN
Live 1-Min Summaries (All Tickers)

GET https://api.orats.io/datav2/live/one-minute/summaries?token=YOUR_TOKEN
Historical (Aug 2020 to 1 min ago)
Historical Live 1-Min Strikes Chain

GET https://api.orats.io/datav2/hist/live/one-minute/strikes/chain?ticker=AAPL&tradeDate=202512051430&token=YOUR_TOKEN
Historical Live 1-Min Strikes by OPRA (Single Date)

GET https://api.orats.io/datav2/hist/live/one-minute/strikes/option?ticker=AAPL251219C00160000&tradeDate=202512051430&token=YOUR_TOKEN
Historical Live 1-Min Strikes by OPRA (Date Range - Max 40 Days)

GET https://api.orats.io/datav2/hist/live/one-minute/strikes/option?ticker=AAPL251219C00160000&tradeDate=202511050930,202512051600&token=YOUR_TOKEN
Historical Live 1-Min Implied Monies (Max 20 Days Range)

GET https://api.orats.io/datav2/hist/live/one-minute/monies/implied?ticker=AAPL&tradeDate=202511050930,202512051600&token=YOUR_TOKEN
Historical Live 1-Min Summaries (Max 40 Days Range)

GET https://api.orats.io/datav2/hist/live/one-minute/summaries?ticker=AAPL&tradeDate=202511050930,202512051600&token=YOUR_TOKEN
FORMAT OPTIONS
JSON (default)

GET https://api.orats.io/datav2/live/strikes?ticker=AAPL&token=YOUR_TOKEN
CSV

GET https://api.orats.io/datav2/live/strikes.csv?ticker=AAPL&token=YOUR_TOKEN
Note: All intraday endpoints return CSV format only.

NOTES
Replace
YOUR_TOKEN
with your actual API token
Live data requires OPRA/Cboe agreements: https://dashboard.orats.com/api-console
OPRA format: 6-char ticker + YYMMDD + C/P + 8-digit strike (price × 1000)
Intraday tradeDate format: YYYYMMDDHHMM (EST timezone)
Max 10 tickers per request for comma-delimited endpoints