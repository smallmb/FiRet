"""按数据库股票清单补齐最近五年日线，并保存逐只采集结果以便重试。"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from datetime import date, datetime, timedelta, timezone
import json
import logging
import os
from pathlib import Path
import sys
from threading import local
from zoneinfo import ZoneInfo

# 批量采集主要等待网络，限制数值库线程，避免 Windows 为每个任务预留大量内存。
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[variable] = "1"

from dotenv import load_dotenv
from sqlalchemy import text

BACK_DIRECTORY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACK_DIRECTORY))
load_dotenv(BACK_DIRECTORY / ".env")

from app.core.database import get_engine
from app.integrations.akshare.market import normalize_stock_bar_volume
from app.repositories.market_repository import _bar_row, log_sync, save_quotes
from market_data import _bar_records, _quote_records, _stock_currency

LOGGER = logging.getLogger("stock_backfill")


def collect_history(job: tuple[str, str, str]) -> dict:
    """与定时采集使用同一日线主源，缺口由下轮重试。"""
    from akshare_worker import _request_frame

    symbol, start, end = job
    market, code = symbol.split(":", 1)
    started = datetime.now(timezone.utc)
    try:
        frame, provider = _request_frame("stock_bars", {
            "market": market, "code": code, "start_date": start, "end_date": end, "adjust": "",
        })
        source_api = "stock_bars"
    except Exception as error:
        return {"symbol": symbol, "status": "failed", "error": type(error).__name__}
    # 使用既有字段转换；保留来源原值，价格关系异常单独记录，不能自行修造价格。
    records = json.loads(frame.to_json(orient="records", date_format="iso"))
    bars = [bar for bar in _bar_records(records) if start <= str(bar["time"])[:10] <= end]
    normalize_stock_bar_volume(bars, market, code, provider)
    warnings = [bar for bar in bars if not (
        0 <= bar["low"] <= min(bar["open"], bar["close"])
        <= max(bar["open"], bar["close"]) <= bar["high"]
    )]
    invalid = [bar for bar in bars if min(bar["open"], bar["close"], bar["high"], bar["low"], bar["volume"], bar["turnover"]) < 0]
    if not bars or invalid:
        return {"symbol": symbol, "status": "failed", "error": "EmptyHistory" if not bars else "NegativeValue"}
    return {"symbol": symbol, "status": "success", "provider": provider, "source_api": source_api, "bars": bars, "started": started,
            "ohlc_warnings": [{key: bar[key] for key in ("time", "open", "high", "low", "close")} for bar in warnings]}


def database_counts() -> dict:
    """读取实际入库数量和日期范围，不将重复更新数量当成新增数量。"""
    result = {}
    with get_engine().connect() as connection:
        for market in ("a", "hk"):
            result[market] = dict(connection.execute(text(
                f"SELECT count(*) AS rows, count(distinct symbol) AS symbols, "
                f"min(trade_date) AS first_day, max(trade_date) AS last_day "
                f"FROM fact_{market}_stock_daily_bar WHERE adjust_mode='none'"
            )).mappings().one())
    return result


def save_history(result: dict, bars: list[dict]) -> int:
    """使用 PostgreSQL COPY 批量写入暂存表，再按原唯一键更新目标表。"""
    symbol = result["symbol"]
    table = "fact_hk_stock_daily_bar" if symbol.startswith("HKEX:") else "fact_a_stock_daily_bar"
    now = datetime.now(timezone.utc)
    market, code = symbol.split(":", 1)
    rows = [_bar_row(symbol, bar, currency=_stock_currency(market, code),
                     provider=f"AKShare · {result['provider']}", source_api=result["source_api"],
                     now=now, adjust_mode="none") for bar in bars]
    columns = tuple(rows[0])
    fields = ",".join(columns)
    updates = ",".join(f"{field}=excluded.{field}" for field in columns if field not in {"symbol", "trade_date", "adjust_mode"})
    # 表名和列名全部由程序固定生成，股票代码与行情值通过 COPY 参数传入。
    with get_engine().begin() as connection:
        with connection.connection.driver_connection.cursor() as cursor:
            cursor.execute(f"CREATE TEMP TABLE IF NOT EXISTS daily_backfill_stage ON COMMIT DELETE ROWS AS SELECT {fields} FROM {table} WITH NO DATA")
            with cursor.copy(f"COPY daily_backfill_stage ({fields}) FROM STDIN") as copy:
                for row in rows:
                    copy.write_row(tuple(row[field] for field in columns))
            cursor.execute(f"INSERT INTO {table} ({fields}) SELECT {fields} FROM daily_backfill_stage WHERE true ON CONFLICT (symbol,trade_date,adjust_mode) DO UPDATE SET {updates}")
    return len(rows)


def main() -> int:
    """登记港股清单，按市场完整回填，并把成功或失败结果持久化。"""
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    import requests
    original_request = requests.Session.request

    def bounded_request(session, method, url, **kwargs):
        """仅在本次独立回填脚本中为旧行情接口补充网络超时。"""
        if kwargs.get("timeout") is None:
            kwargs["timeout"] = 12
        return original_request(session, method, url, **kwargs)

    requests.Session.request = bounded_request
    source_connections = local()

    def pooled_get(url, **kwargs):
        """每条采集线程复用自己的 HTTP 连接，避免逐只股票重复建立 TLS 连接。"""
        if not hasattr(source_connections, "session"):
            source_connections.session = requests.Session()
        return source_connections.session.get(url, **kwargs)

    requests.get = pooled_get
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--markets", default="CN,HKEX", help="回填市场，逗号分隔")
    parser.add_argument("--symbols", default="", help="可选的重试股票代码，逗号分隔")
    parser.add_argument("--workers", type=int, default=6, help="并发采集线程数")
    parser.add_argument("--report", default="../.runtime/stock-daily-backfill.json", help="逐只核验结果文件")
    parser.add_argument("--resume", action="store_true", help="读取同一核验文件，跳过成功股票并重试未完成股票")
    parser.add_argument("--skip-catalog", action="store_true", help="港股清单已登记时直接使用数据库目录")
    parser.add_argument("--start-date", default="", help="只补指定日期起的行情，格式 YYYY-MM-DD，默认最近五年")
    arguments = parser.parse_args()
    markets = arguments.markets.split(",")
    if not set(markets) <= {"CN", "HKEX"}:
        parser.error("市场仅支持 CN、HKEX")
    now = datetime.now(ZoneInfo("Asia/Shanghai"))
    start = date.fromisoformat(arguments.start_date).isoformat() if arguments.start_date else (now.date() - timedelta(days=365 * 5)).isoformat()
    # 香港收盘竞价在 16:10 前结束，预留上游结算时间，避免将盘中 K 线作为收盘数据。
    ends = {"CN": now.date() if now.hour >= 16 else now.date() - timedelta(days=1),
            "HKEX": now.date() if (now.hour, now.minute) >= (16, 30) else now.date() - timedelta(days=1)}
    if any(start > ends[market].isoformat() for market in markets):
        parser.error("起始日超过所选市场可采集的收盘日期")
    before = database_counts()
    if "HKEX" in markets and not arguments.symbols and not arguments.skip_catalog:
        from akshare_worker import _request_frame
        LOGGER.info("获取港股完整行情清单")
        frame, provider = _request_frame("quotes_hk", {})
        quotes = _quote_records(json.loads(frame.to_json(orient="records", date_format="iso")), "HKEX")
        if not quotes:
            raise RuntimeError("港股清单为空，停止回填")
        for quote in quotes:
            quote["volume_unit"] = "share"
        save_quotes(quotes, f"AKShare · {provider}", "quotes_hk")
        LOGGER.info("已登记港股 %s 只", len(quotes))
    if arguments.symbols:
        symbols = sorted(set(arguments.symbols.split(",")))
    else:
        symbols = []
        with get_engine().connect() as connection:
            for market, table in (("CN", "dim_a_stock"), ("HKEX", "dim_hk_stock")):
                if market in markets:
                    symbols.extend(connection.execute(text(f"SELECT symbol FROM {table} WHERE is_active ORDER BY symbol")).scalars())
    jobs = [(symbol, start, ends["HKEX" if symbol.startswith("HKEX:") else "CN"].isoformat()) for symbol in symbols]
    report_path = (BACK_DIRECTORY / arguments.report).resolve()
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report = {"started_at": now.isoformat(), "start_date": start, "end_dates": ends, "adjust_mode": "none", "before": before, "total": len(jobs), "results": []}
    if arguments.resume and report_path.exists():
        previous = json.loads(report_path.read_text(encoding="utf-8"))
        if previous["start_date"] != start or any(previous["end_dates"][market] != str(ends[market]) for market in markets):
            raise ValueError("续传文件日期范围与本次不同，请使用新的结果文件")
        report["before"] = previous["before"]
        report["results"] = [item for item in previous["results"] if item["status"] == "success"]
        completed = {item["symbol"] for item in report["results"]}
        jobs = [job for job in jobs if job[0] not in completed]

    def checkpoint() -> None:
        """以临时文件原子替换进度，避免中断留下半份 JSON。"""
        temporary = report_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(report, ensure_ascii=False, default=str, indent=2), encoding="utf-8")
        temporary.replace(report_path)

    checkpoint()
    LOGGER.info("开始回填 %s 只股票，起始日 %s，截止日 %s", len(jobs), start, ends)
    with ThreadPoolExecutor(max_workers=max(1, min(12, arguments.workers))) as pool:
        pending = iter(jobs)
        futures = {}
        # 仅保留少量在途任务，避免抓取快于写入时将全市场日线堆积到内存。
        for job in [next(pending, None) for _ in range(max(1, min(12, arguments.workers)) * 2)]:
            if job:
                futures[pool.submit(collect_history, job)] = job[0]
        while futures:
            done, _ = wait(futures, return_when=FIRST_COMPLETED)
            future = next(iter(done))
            started = datetime.now(timezone.utc)
            try:
                result = future.result()
                started = result.pop("started", started)
                bars = result.pop("bars", [])
                if result["status"] == "success":
                    count = save_history(result, bars)
                    result.update(rows=count, first_day=bars[0]["time"], last_day=bars[-1]["time"])
            except Exception as error:
                result = {"symbol": futures[future], "status": "failed", "error": type(error).__name__}
            log_sync(f"backfill:{result['symbol']}:none", result["status"], started, datetime.now(timezone.utc), result.get("rows", 0), result.get("error"))
            report["results"].append(result)
            futures.pop(future)
            job = next(pending, None)
            if job:
                futures[pool.submit(collect_history, job)] = job[0]
            number = len(report["results"])
            if number % 25 == 0 or not futures:
                checkpoint()
                failed = sum(item["status"] == "failed" for item in report["results"])
                LOGGER.info("进度 %s/%s，成功 %s，失败 %s", number, report["total"], number - failed, failed)
    report["after"] = database_counts()
    report["completed_at"] = datetime.now(ZoneInfo("Asia/Shanghai")).isoformat()
    checkpoint()
    LOGGER.info("数据库结果 %s；核验文件 %s", report["after"], report_path)
    return int(any(item["status"] == "failed" for item in report["results"]))


if __name__ == "__main__":
    raise SystemExit(main())
