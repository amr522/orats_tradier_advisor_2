import asyncio
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.append(str(ROOT_DIR))

from app.core.health_checks import run_external_health_checks


async def main():
    results = await run_external_health_checks()
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
