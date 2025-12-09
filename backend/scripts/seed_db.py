"""
Database seed script for default data
Populates symbols and settings tables with default data.
"""
import os
import sys
import asyncio
from decimal import Decimal
from datetime import date
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Add the app directory to sys.path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from app.db.models import Symbol, Setting
from app.utils.enums import SymbolType
from app.core.config import settings as app_settings


def seed_database():
    # Create database engine and session
    if app_settings.database_url:
        database_url = app_settings.database_url
    else:
        # Construct database URL from individual components
        import urllib.parse
        password_encoded = urllib.parse.quote_plus(app_settings.postgres_password)
        database_url = f"postgresql://{app_settings.postgres_user}:{password_encoded}@{app_settings.postgres_host}:{app_settings.postgres_port}/{app_settings.postgres_db}"
    
    engine = create_engine(database_url)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()
    
    try:
        # Add default symbols
        default_symbols = [
            {"ticker": "SPY", "name": "SPDR S&P 500 ETF", "type": SymbolType.ETF.value, "is_active": True},
            {"ticker": "QQQ", "name": "Invesco QQQ Trust", "type": SymbolType.ETF.value, "is_active": True},
            {"ticker": "TQQQ", "name": "ProShares UltraPro QQQ", "type": SymbolType.LEVERAGED_ETF.value, "is_active": True},
            {"ticker": "SQQQ", "name": "ProShares UltraPro Short QQQ", "type": SymbolType.LEVERAGED_ETF.value, "is_active": True},
            {"ticker": "SPXL", "name": "Direxion Daily S&P 500 Bull 3X Shares", "type": SymbolType.LEVERAGED_ETF.value, "is_active": True},
            {"ticker": "AAPL", "name": "Apple Inc.", "type": SymbolType.STOCK.value, "is_active": True},
            {"ticker": "MSFT", "name": "Microsoft Corporation", "type": SymbolType.STOCK.value, "is_active": True},
            {"ticker": "GOOGL", "name": "Alphabet Inc.", "type": SymbolType.STOCK.value, "is_active": True},
            {"ticker": "AMZN", "name": "Amazon.com, Inc.", "type": SymbolType.STOCK.value, "is_active": True},
            {"ticker": "TSLA", "name": "Tesla, Inc.", "type": SymbolType.STOCK.value, "is_active": True},
        ]
        
        for sym_data in default_symbols:
            existing_symbol = db.query(Symbol).filter(Symbol.ticker == sym_data["ticker"]).first()
            if not existing_symbol:
                symbol = Symbol(**sym_data)
                db.add(symbol)
        
        # Add default settings
        default_settings = [
            {"key": "min_conviction", "value": "70", "description": "Minimum conviction threshold for trade recommendations"},
            {"key": "max_new_trades_per_day", "value": "3", "description": "Maximum new trades per day"},
            {"key": "max_positions_per_symbol", "value": "2", "description": "Maximum open positions per symbol"},
            {"key": "max_leveraged_spread_positions", "value": "2", "description": "Maximum leveraged ETF spread positions"},
            {"key": "dte_long_min", "value": "30", "description": "Minimum DTE for long options"},
            {"key": "dte_long_max", "value": "60", "description": "Maximum DTE for long options"},
            {"key": "dte_spread_min", "value": "30", "description": "Minimum DTE for spreads"},
            {"key": "dte_spread_max", "value": "100", "description": "Maximum DTE for spreads"},
            {"key": "scan_interval_minutes", "value": "15", "description": "Interval for market scans in minutes"},
            {"key": "sentiment_refresh_minutes", "value": "60", "description": "Interval for sentiment refresh in minutes"},
            {"key": "min_pop_normal_spread", "value": "0.60", "description": "Minimum POP for normal credit spreads"},
            {"key": "min_pop_leveraged_spread", "value": "0.70", "description": "Minimum POP for leveraged ETF credit spreads"},
        ]
        
        for setting_data in default_settings:
            existing_setting = db.query(Setting).filter(Setting.key == setting_data["key"]).first()
            if not existing_setting:
                setting = Setting(**setting_data)
                db.add(setting)
        
        # Commit the changes
        db.commit()
        print("Database seeded successfully with default symbols and settings.")
        
    except Exception as e:
        print(f"Error seeding database: {str(e)}")
        db.rollback()
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()