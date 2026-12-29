"""补齐广度所需的近期缺口，不用旧日线拼出看似完整的均线。"""
import asyncio
from datetime import date, datetime, timezone
import httpx
from sqlalchemy.dialects.postgresql import insert
from app.adapters.akshare.recent_daily import fetch_recent_daily
from app.platform.database import get_session_factory
from app.modules.quotes.models import AStockDailyBar


async def sync_recent_stock_history(symbols: list[str], target: date, *, limit: int = 6000) -> int:
    """复用连接有限并发抓取最近十根不复权日线，只插入缺失记录。"""
    semaphore = asyncio.Semaphore(4)
    rows = []
    now = datetime.now(timezone.utc)
    async with httpx.AsyncClient(timeout=8, headers={"Referer":"https://gu.qq.com"}) as client:
        async def fetch(symbol):
            async with semaphore:
                try:
                    records = await fetch_recent_daily(client, symbol, target)
                    return [dict(row, fetched_at=now) for row in records]
                except (httpx.HTTPError, ValueError, KeyError, TypeError):
                    return []
        tasks = [asyncio.create_task(fetch(symbol)) for symbol in symbols[:limit]]
        done, pending = await asyncio.wait(tasks, timeout=180) if tasks else (set(), set())
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
        for task in done:
            if not task.exception():
                rows.extend(task.result())
    inserted = 0
    with get_session_factory()() as session, session.begin():
        for start in range(0, len(rows), 1000):
            # 只补缺失的日线，不覆盖既有行情和来源。
            result = session.execute(insert(AStockDailyBar).values(rows[start:start + 1000])
                .on_conflict_do_nothing(index_elements=['symbol','trade_date','adjust_mode'])
                .returning(AStockDailyBar.symbol))
            inserted += len(result.scalars().all())
    return inserted
