# Security Guidelines & API Keys for ORATS-Tradier Advisor

## API Keys Required

The system requires several API keys to function properly. These should be kept secure and never committed to version control.

### Required API Keys

1. **ORATS API Key**
   - Purpose: Primary source for option analytics (greeks, IV/HV, skew, earnings, liquidity)
   - Required: Yes
   - How to obtain:
     - Sign up at https://www.orats.io/
     - Navigate to account settings to generate API key
   - Permissions needed: Core, Summary, and Strike data access

2. **Tradier API Key**
   - Purpose: Live underlying and option quotes, P&L tracking
   - Required: Yes
   - How to obtain:
     - Sign up at https://developer.tradier.com/
     - Navigate to My Account > Applications to create a new application
   - Permissions needed: Market data access (both sandbox and live as needed)

3. **FRED API Key**
   - Purpose: Daily macro snapshot (risk-on/off score, rates trend, yield curve)
   - Required: Yes
   - How to obtain:
     - Visit https://fred.stlouisfed.org/api/
     - Click "Get API Key" and follow the instructions
   - Permissions: Free tier is sufficient for daily macro data

4. **LLM Provider API Key**
   - Purpose: News sentiment analysis, exit decisions, explanations
   - Required: Yes
   - Supported providers:
     - DeepSeek (recommended): https://www.deepseek.com/
     - OpenAI: https://platform.openai.com/
     - Google AI: https://ai.google.dev/
     - Any compatible OpenAI-style API
   - How to obtain: Each provider has its own API key generation process

5. **NewsAPI.org API Key**
   - Purpose: News aggregation and sentiment analysis
   - Required: Yes (replaces X.com/Twitter and Reddit APIs)
   - How to obtain:
     - Visit https://newsapi.org/
     - Sign up for a free account
     - Navigate to "Your Account" to get your API key
   - Permissions: Basic plan is sufficient for most use cases

### Optional API Keys

These are not currently used but may be integrated in future versions:

1. **Google AI API Key** (if using Google models)
   - For advanced search and reasoning capabilities

## Security Best Practices

### Environment Variables
- Store all API keys in environment variables, not in code
- Use the provided `.env.example` as template for your `.env` file
- Never commit `.env` files to version control
- The `.gitignore` should already include patterns to prevent accidental commits

### Access Management
- Use unique API keys for different environments (development, staging, production)
- Rotate API keys regularly, especially if there's any suspicion of compromise
- Restrict API keys where possible (some providers offer IP whitelisting)

### Key Storage
- For production deployments, use secure secret management (HashiCorp Vault, AWS Secrets Manager, etc.)
- For local development, use environment variables or encrypted files
- The system is designed to run locally only - do not deploy to shared hosts without proper security consideration

## Configuration

### Environment File Setup
1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
2. Fill in your API keys:
   ```bash
   ORATS_API_KEY=your_actual_orats_key
   TRADIER_API_KEY=your_actual_tradier_key
   FRED_API_KEY=your_actual_fred_key
   LLM_API_KEY=your_actual_llm_key
   NEWS_API_KEY=your_actual_newsapi_key
   ```

### Testing Your Keys
- Run the system with `uvicorn app.main:app --reload`
- Check logs for any authentication errors
- Verify data is being fetched from each provider

## Troubleshooting

### Common Issues

1. **API Key Authentication Errors**
   - Verify your API keys are correctly entered
   - Check rate limits for each provider
   - Ensure API keys have not expired

2. **Missing Data**
   - Confirm your API subscription level includes the data you need
   - Check that your API keys have the correct permissions

3. **Rate Limiting**
   - Implement appropriate delays if hitting rate limits
   - Consider upgrading provider plans if needed
   - Use caching for frequently requested data

### Verification Steps
1. Test ORATS connectivity by fetching sample data
2. Test Tradier connectivity for quotes
3. Verify FRED data downloads successfully
4. Confirm NewsAPI returns articles
5. Test LLM calls to ensure they complete successfully

## Compliance Considerations

### Data Usage
- Ensure compliance with each provider's terms of service
- Be aware of data redistribution restrictions
- Respect rate limits to prevent service disruptions

### User Data
- The system stores trade recommendations and positions locally
- Ensure local database is protected with appropriate access controls
- Consider encrypting sensitive data at rest

## Support and Maintenance

### Updating Keys
- Establish a process for rotating keys regularly
- Monitor for deprecated API versions
- Keep backup keys available during transitions

### Monitoring
- Watch for API error rates in logs
- Set up alerts for authentication failures
- Monitor data freshness and completeness

This system is designed to run locally only. Keep all API keys secure and never expose them in client-side code or public repositories.