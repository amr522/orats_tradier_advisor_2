import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.append(str(ROOT_DIR))

from app.api import deps


async def run_debug(symbols, max_trades, output_json):
    db = deps.SessionLocal()
    service = deps.build_advisor_service(db)
    try:
        result = await service.run_debug_scan(db_session=db, symbols=symbols, max_trades=max_trades)
        if output_json:
            print(json.dumps(result, indent=2))
        else:
            print("Selected trades:")
            for trade in result.get("selected_trades", []):
                print(f"- {trade['symbol']} {trade['strategy_type']} conv={trade['conviction']}")

            for symbol, info in result.get("symbols", {}).items():
                print(f"\n[{symbol}]")
                feats = info.get("features") or {}
                trend = feats.get("trend", {}) if isinstance(feats, dict) else {}
                vol = feats.get("vol", {}) if isinstance(feats, dict) else {}
                print(f"  Trend regime: {trend.get('trend_regime_tag')}, ADX: {trend.get('adx_14')}")
                print(f"  Vol regime: {vol.get('vol_regime_tag')}, IV pctile: {vol.get('iv_pctile_1y')}")
                if info.get("rejection_reasons"):
                    print("  Rejections:", ", ".join(info["rejection_reasons"]))
                if info.get("selected_trades"):
                    print("  Selected trades:")
                    for t in info["selected_trades"]:
                        print(f"    - {t['strategy_type']} conv={t['conviction']} flags={t.get('flags')}")
                elif info.get("candidates"):
                    print(f"  Candidates considered: {len(info['candidates'])}")
        return result
    finally:
        try:
            db.close()
        except Exception:
            pass
        closers = []
        for client in (
            service.orats_client,
            service.tradier_client,
            service.fred_client,
            service.news_client,
            service.llm_client,
        ):
            close_method = getattr(client, "close", None)
            if close_method:
                closers.append(close_method())
        if closers:
            await asyncio.gather(*closers, return_exceptions=True)


def parse_args():
    parser = argparse.ArgumentParser(description="Run advisor debug scan")
    parser.add_argument("--symbols", type=str, default=None, help="Comma-separated tickers")
    parser.add_argument("--max-trades", type=int, default=5, help="Max trades to return")
    parser.add_argument("--json", action="store_true", help="Print raw JSON output")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    symbols_list = [s.strip().upper() for s in args.symbols.split(",") if s.strip()] if args.symbols else None
    asyncio.run(run_debug(symbols_list, args.max_trades, args.json))
