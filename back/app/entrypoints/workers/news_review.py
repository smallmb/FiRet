"""指定股票的增量新闻核验，默认仅预览，显式开启后按请求总预算运行。"""
import argparse
import asyncio
import logging
from contextlib import asynccontextmanager
from app.modules.news import review_schedule as schedule
from app.platform.collector_lock import collector_lock
from datetime import datetime, timezone
from pathlib import Path
from time import monotonic, sleep
from types import SimpleNamespace

from dotenv import load_dotenv
from sqlalchemy import select

from app.adapters.news_models import NewsAPI, ModelUnavailable, load_config
from app.modules.instruments.instrument_model import InstrumentDimension as I
from app.modules.news.batch_review import classify, eligible
from app.modules.news.review_store import location, read, save
from app.modules.news.stock_sentiment import read_events
from app.platform.database import get_session_factory


def candidates(symbol, config, limit):
    """一次只读取页面最近事件，在请求模型前归还数据库连接。"""
    now = datetime.now(timezone.utc)
    with get_session_factory()() as session:
        row = session.execute(select(I.symbol, I.name, I.instrument_id).where(
            I.symbol == symbol, I.instrument_type == "stock")).one_or_none()
        if row is None:
            raise ValueError("找不到证券 " + symbol)
        stock = SimpleNamespace(**row._mapping)
        events, _ = read_events(session, stock, now)
    pending = []
    for event in events[:10]:
        path = location(stock, event, config)
        if eligible(event) and not read(path, now):
            pending.append((path, event))
    return stock, pending[:limit]


def tick():
    """每轮至多发送一批，锁定额度并轮换证券。失败的请求同样计费。"""
    if not schedule.plan().enabled:
        return
    with collector_lock(76002819) as acquired:
        if not acquired:
            return
        settings = schedule.plan()
        stats = schedule.usage()
        if not settings.enabled or not settings.symbols or stats.calls >= settings.daily:
            return
        config = load_config()
        if not config.configured:
            return
        for _ in settings.symbols:
            symbol = settings.symbols[stats.cursor % len(settings.symbols)]
            stats.cursor += 1
            stock, pending = candidates(symbol, config, settings.batch)
            if not pending:
                continue
            # 发出请求前预扣，自动任务的漏项在下次轮询补齐，禁止越过预算。
            if schedule.plan() != settings:
                return
            stats.calls += 1
            stats.total += len(pending)
            stats.status = symbol + " 核验中"
            schedule.persist(schedule.USAGE, stats)
            try:
                results, _ = classify(stock.name, [e for _, e in pending], NewsAPI(config), 1)
                for index, facts in results.items():
                    save(pending[index][0], facts)
                stats.valid += len(results)
                stats.status = f"{symbol} 最近有效 {len(results)}/{len(pending)}"
            except ModelUnavailable:
                stats.status = symbol + " 服务不可用，请检查模型设置"
            schedule.persist(schedule.USAGE, stats)
            return
        stats.status = "当前没有待核验事件"
        schedule.persist(schedule.USAGE, stats)


@asynccontextmanager
async def lifespan(app):
    """跟随后端生命周期：启动时异步核对退市名单，并维持新闻核验循环（默认关闭）。"""
    async def startup_delist_check():
        try:
            from app.modules.instruments.delisting import sync_delisted_stocks

            await asyncio.to_thread(sync_delisted_stocks)
        except Exception as exc:
            logging.warning("启动退市股票核对失败（不影响主服务）：%s: %s", type(exc).__name__, exc)

    async def loop():
        while True:
            try:
                await asyncio.to_thread(tick)
            except Exception as exc:
                logging.warning("新闻自动核验暂停至下轮，异常类型 %s", type(exc).__name__)
            await asyncio.sleep(300)

    delist_task = asyncio.create_task(startup_delist_check())
    task = asyncio.create_task(loop())
    try:
        yield
    finally:
        delist_task.cancel()
        task.cancel()
        await asyncio.gather(delist_task, task, return_exceptions=True)


def main():
    """轮询次数和模型调用数均有上限，补发也消耗预算。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("symbols", nargs="+")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--limit", type=int, default=4, choices=range(1, 11))
    parser.add_argument("--calls", type=int, default=2)
    parser.add_argument("--rounds", type=int, default=1)
    args = parser.parse_args()
    if args.calls < 1 or args.rounds < 1:
        parser.error("调用和轮询次数必须大于零")
    load_dotenv(Path(__file__).resolve().parents[3] / ".env")
    remaining = args.calls
    for turn in range(args.rounds):
        if turn:
            sleep(300)
        for symbol in dict.fromkeys(args.symbols):
            config = load_config()
            stock, pending = candidates(symbol, config, args.limit)
            print(f"{symbol} 本轮待处理 {len(pending)} 条", flush=True)
            if not args.apply or not pending:
                continue
            api = NewsAPI(config)
            while pending and remaining:
                batch, pending = pending[:3], pending[3:]
                start = monotonic()
                results, used = classify(stock.name, [e for _, e in batch], api, remaining)
                remaining -= used
                for index, facts in results.items():
                    save(batch[index][0], facts)
                print(f"有效 {len(results)}/{len(batch)} 请求 {used} 耗时 {monotonic()-start:.1f} 秒", flush=True)
            if not remaining:
                print("本次调用额度已用完")
                return


if __name__ == "__main__":
    try:
        main()
    except (ModelUnavailable, ValueError) as exc:
        raise SystemExit(str(exc)) from None
