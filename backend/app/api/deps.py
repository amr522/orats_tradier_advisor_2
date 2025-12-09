from fastapi import Depends
from sqlalchemy.orm import Session
from typing import Optional

from app.core.config import get_settings
from app.db.session import get_db, SessionLocal
from app.data.orats_client import ORATSClient
from app.data.tradier_client import TradierClient
from app.data.fred_client import FREDClient
from app.data.news_client import NewsClient
from app.data.llm_client import LLMClient
from app.domain import advisor as advisor_module
from app.domain import features_orats, features_ta, llm_mappers, exits
from app.domain.services.service_advisor import AdvisorService
from app.domain.services.service_sentiment import SentimentService
from app.domain.services.service_macro import MacroService
from app.domain.services.service_positions import PositionsService


def _build_clients(settings, client_timeout: Optional[float] = None):
    """Instantiate external clients; return None per provider if key missing."""
    clients = {
        "orats_client": None,
        "tradier_client": None,
        "fred_client": None,
        "news_client": None,
        "llm_client": None,
    }

    try:
        if settings.orats_api_key:
            clients["orats_client"] = ORATSClient(
                api_key=settings.orats_api_key,
                base_url=settings.orats_base_url,
                timeout=client_timeout or 30.0,
            )
    except Exception:
        clients["orats_client"] = None

    try:
        if settings.tradier_api_key:
            clients["tradier_client"] = TradierClient(
                api_key=settings.tradier_api_key,
                base_url=settings.tradier_base_url,
                env=settings.tradier_env,
                timeout=client_timeout or 30.0,
            )
    except Exception:
        clients["tradier_client"] = None

    try:
        if settings.fred_api_key:
            clients["fred_client"] = FREDClient(
                api_key=settings.fred_api_key,
                base_url=settings.fred_base_url,
                timeout=client_timeout or 30.0,
            )
    except Exception:
        clients["fred_client"] = None

    try:
        if settings.news_api_key:
            clients["news_client"] = NewsClient(
                news_api_key=settings.news_api_key,
                timeout=client_timeout or 30.0,
            )
    except Exception:
        clients["news_client"] = None

    base_url = None
    if settings.llm_provider == "deepseek":
        base_url = settings.deepseek_base_url
    elif settings.llm_provider == "google":
        base_url = settings.google_ai_base_url

    try:
        # Prefer provider-specific key first when provider is deepseek
        llm_key = None
        if settings.llm_provider == "deepseek":
            llm_key = settings.deepseek_api_key or settings.llm_api_key
        else:
            llm_key = settings.llm_api_key or settings.deepseek_api_key

        if llm_key:
            clients["llm_client"] = LLMClient(
                provider=settings.llm_provider,
                api_key=llm_key,
                base_url=base_url,
                news_sentiment_model=settings.news_sentiment_model,
                exit_decision_model=settings.exit_decision_model,
                explanation_model=settings.explanation_model,
                timeout=client_timeout or 60.0,
            )
    except Exception:
        clients["llm_client"] = None

    return clients


def get_advisor_service(db: Session = Depends(get_db)) -> AdvisorService:
    """
    Dependency to construct AdvisorService with all required collaborators.
    """
    return build_advisor_service(db)


def build_advisor_service(db: Session, client_timeout: Optional[float] = None) -> AdvisorService:
    """Create AdvisorService consistently for API and CLI callers."""
    settings = get_settings()
    clients = _build_clients(settings, client_timeout=client_timeout)

    return AdvisorService(
        db_session=db,
        features_orats_module=features_orats,
        advisor_module=advisor_module,
        features_ta_module=features_ta,
        llm_mappers_module=llm_mappers,
        **clients,
    )


def build_services_for_scheduler():
    """
    Construct long-lived service instances for the scheduler startup path.
    """
    settings = get_settings()
    clients = _build_clients(settings)
    db_session = SessionLocal()

    advisor_service = AdvisorService(
        db_session=db_session,
        features_orats_module=features_orats,
        advisor_module=advisor_module,
        features_ta_module=features_ta,
        llm_mappers_module=llm_mappers,
        **clients,
    )

    sentiment_service = SentimentService(
        db_session=db_session,
        features_orats_module=features_orats,
        advisor_module=advisor_module,
        features_ta_module=features_ta,
        llm_mappers_module=llm_mappers,
        **clients,
    )

    macro_service = MacroService(
        db_session=db_session,
        fred_client=clients["fred_client"],
    )

    positions_service = PositionsService(
        db_session=db_session,
        exits_module=exits,
        features_orats_module=features_orats,
        features_ta_module=features_ta,
        llm_mappers_module=llm_mappers,
        **clients,
    )

    return advisor_service, sentiment_service, macro_service, positions_service
