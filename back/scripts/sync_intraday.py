"""手动回填当前可获取的最近分钟行情。"""

import argparse
import asyncio
import json
import logging
from pathlib import Path
import sys

from dotenv import load_dotenv

BACK_DIRECTORY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACK_DIRECTORY))
load_dotenv(BACK_DIRECTORY / ".env")

from app.collectors.market.intraday import sync_intraday_data


def main() -> int:
    """指定证券列表时仅回填这些证券，默认覆盖已有跟踪清单。"""
    parser = argparse.ArgumentParser(description="保存 AKShare 最近的一分钟行情")
    parser.add_argument("--symbols", default="", help="逗号分隔的统一证券代码")
    parser.add_argument("--watch", action="store_true", help="仅跟踪已打开的股票详情，无需启动全量调度器")
    arguments = parser.parse_args()
    if arguments.watch:
        from app.modules.quotes.intraday import sync_watched_stocks

        async def watch():
            """轻量联调模式，按分钟检查订阅。"""
            while True:
                await sync_watched_stocks()
                await asyncio.sleep(60)

        asyncio.run(watch())
        return 0
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    symbols = [symbol.strip().upper() for symbol in arguments.symbols.split(",") if symbol.strip()] or None
    result = asyncio.run(sync_intraday_data(symbols))
    print(json.dumps(result))
    return 0 if result["succeeded"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
