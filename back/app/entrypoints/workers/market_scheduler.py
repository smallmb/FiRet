"""运行一次行情同步或启动独立的收盘后定时采集进程。"""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
import sys
from datetime import datetime, timedelta
from threading import Lock
from zoneinfo import ZoneInfo
from pathlib import Path

from dotenv import load_dotenv

BACK_DIRECTORY = Path(__file__).resolve().parents[3]
load_dotenv(BACK_DIRECTORY / ".env")
if str(BACK_DIRECTORY) not in sys.path:
    sys.path.insert(0, str(BACK_DIRECTORY))

from app.platform.database import get_engine
from app.platform.collector_lock import collector_lock
from app.modules.quotes.sync import sync_market_data
from app.modules.quotes.intraday import sync_watched_stocks, sync_index_quotes, trading_window, sync_primary_index_minutes
from app.modules.quotes.history import sync_history_backfill
from app.modules.market_analysis.community import sync_community_trends
from app.modules.instruments.logos import sync_market_mover_logos
from app.modules.market_analysis.breadth import sync_market_breadth
from app.modules.quotes.eod import sync_eod_stock_quotes, sync_latest_stock_days
from app.modules.quotes.trading_calendar import session_context


def _arguments() -> argparse.Namespace:
    """解析单次同步、定时运行与回填参数。"""
    parser = argparse.ArgumentParser(description="将 A 股、港股与指数行情同步到 PostgreSQL")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--once", action="store_true", help="执行一次采集后退出")
    mode.add_argument("--schedule", action="store_true", help="启动独立收盘后定时任务")
    parser.add_argument("--scope", choices=("all", "stock", "index"), default="all")
    parser.add_argument("--minutes-only", action="store_true", help="只调度分钟行情，日线采集保持独立")
    parser.add_argument("--symbols", default="", help="需要历史 K 线的证券代码，逗号分隔")
    parser.add_argument("--adjust", choices=("none", "qfq", "hfq"), default=None, help="日 K 复权方式")
    parser.add_argument("--years", type=int, default=5, help="首次回填年数")
    parser.add_argument("--quotes-only", action="store_true", help="只同步报价和指数，不回填日 K")
    return parser.parse_args()


def _check_database() -> None:
    """确认 PostgreSQL 可连接后才发起行情请求。"""
    with get_engine().connect():
        pass


def _run_once(arguments: argparse.Namespace) -> dict[str, int]:
    """执行单轮行情采集与持久化。"""
    symbols = [value.strip().upper() for value in arguments.symbols.split(",") if value.strip()] or None
    return asyncio.run(sync_market_data(
        symbols,
        adjust_mode=arguments.adjust,
        years=max(1, min(arguments.years, 30)),
        include_history=not arguments.quotes_only,
        scope=arguments.scope,
    ))


def main() -> int:
    """独立运行调度器，避免每个 FastAPI worker 重复启动采集任务。"""
    arguments = _arguments()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    try:
        _check_database()
    except Exception:
        logging.error("无法连接 PostgreSQL；请检查 back/.env 和数据库迁移。")
        return 1

    # A combined legacy scheduler excludes both scoped schedulers. Scoped
    # schedulers share the parent lock but take an exclusive role lock.
    from contextlib import ExitStack
    with ExitStack() as stack:
        acquired = stack.enter_context(collector_lock(734120261105, shared=arguments.scope != "all"))
        if not acquired:
            logging.info("Conflicting combined market collector already running")
            return 1
        if arguments.scope != "all":
            key = {"stock": 734120261108, "index": 734120261109}[arguments.scope]
            if not stack.enter_context(collector_lock(key)):
                logging.info("Market collector role already running: %s", arguments.scope)
                return 1
        if arguments.once:
            result = _run_once(arguments)
            logging.info("Market sync result: %s", result)
            return 0
        return run_scheduler(arguments)


def run_scheduler(arguments: argparse.Namespace) -> int:
    from apscheduler.schedulers.blocking import BlockingScheduler
    from apscheduler.triggers.cron import CronTrigger

    stock = arguments.scope in ("all", "stock")
    index = arguments.scope in ("all", "index")
    scheduler = BlockingScheduler(timezone="Asia/Shanghai")
    from app.modules.quotes.recovery import MinuteRecovery, recover_index_days, recovery_enabled

    # 恢复队列独立限速，不与订阅、盘中轮询共用调度锁。
    recovery = MinuteRecovery(arguments.scope)
    scheduler.add_job(lambda: asyncio.run(recovery.run_batch()), "interval", seconds=20,
                      id="market-minute-recovery", max_instances=1, coalesce=True,
                      next_run_time=datetime.now(ZoneInfo("Asia/Shanghai")) + timedelta(seconds=5))
    full_sync_lock = Lock()

    def market_busy():
        from app.modules.quotes.trading_calendar import collection_window
        now=datetime.now(ZoneInfo('Asia/Shanghai'))
        return any(collection_window(symbol,now) for symbol in ('SSE:600519','HKEX:00700'))

    def history_job():
        if not recovery_enabled():
            return
        if market_busy() or not full_sync_lock.acquire(blocking=False):return
        try:logging.info('Low-rate history: %s', asyncio.run(sync_history_backfill(scope=arguments.scope)))
        finally:full_sync_lock.release()

    def sync_job(label: str) -> None:
        if label == "启动" and not recovery_enabled():
            return
        if not full_sync_lock.acquire(blocking=False):
            logging.warning("Skipped overlapping full market sync: %s", label)
            return
        try:
            logging.info("%s market sync result: %s", label, _run_once(arguments))
        finally:
            full_sync_lock.release()

    minute_lock = Lock()

    def minute_job(bootstrap: bool = False) -> None:
        """每分钟读取分钟线，只把已满十五分钟延迟窗口的股票数据写入数据库。"""
        if not minute_lock.acquire(blocking=False):
            return
        try:
            if index:
                logging.info("Primary index minute rotation: %s", asyncio.run(sync_primary_index_minutes()))
            if stock and bootstrap:
                logging.info("Stock minute sync: %s", asyncio.run(sync_watched_stocks()))
        finally:
            minute_lock.release()

    def retention_job() -> None:
        """启动时及每日收盘后清理过期股票分钟数据。"""
        if not stock:
            return
        from app.modules.quotes.retention import prune_short_term_intraday_data
        logging.info("股票分钟数据保留窗口清理结果：%s", prune_short_term_intraday_data())

    # 独立检查正在浏览的股票，休市期间不触发指数轮询。
    if stock:
        scheduler.add_job(lambda: asyncio.run(sync_watched_stocks()), "interval", seconds=10,
                          id="stock-minute-watch", max_instances=1, coalesce=True)
    scheduler.add_job(minute_job, CronTrigger(day_of_week="mon-fri", hour="9-18", minute="*", second=10, timezone="Asia/Shanghai"), id="market-minute-sync", max_instances=1, coalesce=True, misfire_grace_time=30)
    if index:
        # 全部指数卡片的现货报价独立刷新，分钟数据缺失时也能获取最新快照。
        scheduler.add_job(lambda: logging.info("指数现货同步结果：%s", asyncio.run(sync_index_quotes())),
                          CronTrigger(day_of_week="mon-fri", hour="9-16", second=5, timezone="Asia/Shanghai"),
                          id="market-index-quote-sync", max_instances=1, coalesce=True, misfire_grace_time=10,
                          next_run_time=datetime.now(ZoneInfo("Asia/Shanghai")) + timedelta(seconds=2))
    if index and not arguments.minutes_only:
        def daily_catchup():
            if not recovery_enabled():
                return
            if not full_sync_lock.acquire(blocking=False):return
            try:asyncio.run(recover_index_days(arguments.years))
            finally:full_sync_lock.release()
        scheduler.add_job(daily_catchup,"interval",minutes=10,id="cn-index-daily-catchup",max_instances=1,coalesce=True,
                          next_run_time=datetime.now(ZoneInfo("Asia/Shanghai"))+timedelta(seconds=75))
    scheduler.add_job(lambda: minute_job(True) if recovery_enabled() else None, "date", run_date=datetime.now(ZoneInfo("Asia/Shanghai")) + timedelta(seconds=1), id="minute-bootstrap")
    if not arguments.minutes_only:
        if stock:
            def latest_stock_job():
                if not recovery_enabled():
                    return
                if not full_sync_lock.acquire(blocking=False):
                    return
                try:
                    size = 1 if market_busy() else 20
                    logging.info("股票日线补采结果：%s", asyncio.run(sync_latest_stock_days(per_market=size)))
                finally:
                    full_sync_lock.release()

            scheduler.add_job(latest_stock_job, "interval", minutes=1,
                              id="stock-latest-day-catchup", max_instances=1, coalesce=True,
                              misfire_grace_time=30,
                              next_run_time=datetime.now(ZoneInfo("Asia/Shanghai"))+timedelta(seconds=75))
            for market in ("CN","HKEX"):
                scheduler.add_job(lambda current=market: logging.info(
                    "EOD stock snapshot %s: %s", current, asyncio.run(sync_eod_stock_quotes(current))),
                    "interval", minutes=1,
                    id=f"stock-eod-quote-{market}", max_instances=1, coalesce=True,
                    misfire_grace_time=30,
                    next_run_time=datetime.now(ZoneInfo("Asia/Shanghai"))+timedelta(seconds=40))
            # A 股整市场快照只在收市十五分钟后请求，盘中不抓取实时股票报价。
            scheduler.add_job(lambda: logging.info("社区趋势名单同步：%s", asyncio.run(sync_community_trends())),
                              "interval", minutes=30, id="market-community-trends", max_instances=1,
                              coalesce=True, next_run_time=datetime.now(ZoneInfo("Asia/Shanghai")) + timedelta(seconds=5))
            scheduler.add_job(lambda: logging.info("涨跌榜标的图标同步：%s", asyncio.run(sync_market_mover_logos())),
                              "interval", minutes=60, id="market-mover-logos", max_instances=1,
                              coalesce=True, misfire_grace_time=30,
                              next_run_time=datetime.now(ZoneInfo("Asia/Shanghai")) + timedelta(seconds=8))
        scheduler.add_job(history_job,
                          "interval", minutes=15, id="market-history-backfill", max_instances=1,
                          coalesce=True, misfire_grace_time=30,
                          next_run_time=datetime.now(ZoneInfo("Asia/Shanghai")) + timedelta(seconds=135))
        if stock:
            scheduler.add_job(
                retention_job,
                "date",
                run_date=datetime.now(ZoneInfo("Asia/Shanghai")) + timedelta(seconds=10),
                id="stock-intraday-retention-bootstrap",
            )
            scheduler.add_job(
                retention_job,
                CronTrigger(hour=18, minute=10, timezone="Asia/Shanghai"),
                id="stock-intraday-retention-daily",
                max_instances=1,
                coalesce=True,
                misfire_grace_time=7200,
            )
        scheduler.add_job(lambda: sync_job("启动"), "date", run_date=datetime.now(ZoneInfo("Asia/Shanghai")) + timedelta(seconds=30), id="market-bootstrap")
    for job_id, label, hour, minute in (() if arguments.minutes_only else (
        ("market-midday-sync", "午间", 12, 5),
        ("market-eod-sync", "收盘后", 16, 30),
    )):
        scheduler.add_job(
            lambda current_label=label: sync_job(current_label),
            CronTrigger(day_of_week="mon-fri", hour=hour, minute=minute, timezone="Asia/Shanghai"),
            id=job_id,
            max_instances=1,
            coalesce=True,
            misfire_grace_time=7200,
            replace_existing=True,
        )
    logging.info("已启动独立行情调度器；股票分钟线固定延迟十五分钟入库，盘中不调度实时股票报价或市场广度抓取；A 股广度在收市十五分钟后计算，指数现货按原频率更新。")
    try:
        from app.platform.collector_health import monitor_scheduler
        monitor_scheduler(scheduler)
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        scheduler.shutdown(wait=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
