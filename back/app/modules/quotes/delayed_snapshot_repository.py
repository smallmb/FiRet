"""读取同一交易日的已发布行情，并执行统一的十五分钟延迟校验。"""
from datetime import date, datetime, timedelta
from math import isfinite
from app.modules.quotes.trading_calendar import SHANGHAI,session_context,quote_market_status,session_close_at
from app.platform.database import get_engine,get_session_factory
from app.modules.quotes.snapshot_model import snapshot
from sqlalchemy import select, func, true
DELAY=timedelta(minutes=15)

def _published(market, day, now):
    """榜单和预览使用完全相同的发布时间边界。"""
    return select(snapshot).where(
        snapshot.c.market == market, snapshot.c.trade_date == day,
        snapshot.c.publish_at <= func.clock_timestamp(), snapshot.c.publish_at <= now,
        snapshot.c.finished_at <= now - DELAY, snapshot.c.source_max_at <= now - DELAY,
    )


def latest_published(market,day,now):
    with get_engine().connect() as c:
        row = c.execute(_published(market, day, now).order_by(
            snapshot.c.finished_at.desc()).limit(1)).mappings().first()
    return dict(row) if row else None


def _preview_points(rows, day: date, now: datetime):
    """按来源时点去重，同一时点保留最后发布的修订，忽略跨日及无效报价。"""
    grouped = {}
    for symbol, stamp, price in rows:
        try:
            source = datetime.fromisoformat(stamp)
            value = float(price)
        except (TypeError, ValueError, OverflowError):
            continue
        if source.tzinfo is None or source > now - DELAY or not isfinite(value) or value <= 0:
            continue
        local = source.astimezone(SHANGHAI)
        if local.date() == day:
            grouped.setdefault(symbol, {})[local.isoformat()] = value
    return {symbol: [{"time": stamp, "value": values[stamp]} for stamp in sorted(values)]
            for symbol, values in grouped.items()}


def published_previews(market: str, day: date, now: datetime, symbols: set[str], finished: str):
    """一次仅提取榜单股票的报价字段，截断在榜单所用批次，不读取后续批次。"""
    if not symbols:
        return {}
    batches = _published(market, day, now).where(
        snapshot.c.finished_at <= datetime.fromisoformat(finished)
    ).subquery()
    quote = func.jsonb_array_elements(batches.c.payload).table_valued("value").lateral()
    symbol = quote.c.value.op("->>")("symbol")
    statement = select(symbol, quote.c.value.op("->>")("as_of"), quote.c.value.op("->>")("price")).select_from(
        batches.join(quote, true())
    ).where(symbol.in_(sorted(symbols))).order_by(batches.c.finished_at, batches.c.batch_id)
    with get_engine().connect() as connection:
        return _preview_points(connection.execute(statement), day, now)

def _daily_close_rows(universe,market,day,now,existing_symbols):
    """用已过收盘和发布延时的未复权日 K 补齐同日缺失证券。"""
    from sqlalchemy.orm import aliased
    from app.modules.quotes.models import AStockDailyBar,HKStockDailyBar

    missing=[item["symbol"] for item in universe if item["symbol"] not in existing_symbols]
    if not missing:return []
    model=HKStockDailyBar if market=="HKEX" else AStockDailyBar
    current=aliased(model)
    previous=aliased(model)
    previous_close=select(previous.close).where(previous.symbol==current.symbol,
        previous.adjust_mode=="none",previous.trade_date<day).order_by(previous.trade_date.desc()).limit(1).scalar_subquery()
    close_at=session_close_at("HKEX:00700" if market=="HKEX" else "SSE:600519",day.isoformat())
    release_after=close_at+DELAY
    cutoff=now-DELAY
    statement=select(current.symbol,current.open,current.high,current.low,current.close,current.volume,
        current.turnover,current.currency,current.volume_unit,current.provider,current.source_api,
        current.fetched_at,previous_close.label("previous_close")).where(
        current.symbol.in_(missing),current.trade_date==day,current.adjust_mode=="none",
        current.fetched_at>=release_after,current.fetched_at<=cutoff,
        current.close>0,previous_close>0)
    with get_session_factory()() as session:
        source_rows=session.execute(statement).mappings().all()
    metadata={item["symbol"]:item for item in universe}
    as_of=close_at.isoformat()
    rows=[]
    for source in source_rows:
        item=metadata[source["symbol"]]
        price=float(source["close"])
        baseline=float(source["previous_close"])
        turnover=float(source["turnover"]) if source["turnover"] is not None else None
        # 缺少成交额时不伪造零值，避免污染市场成交额统计。
        if turnover is None:continue
        rows.append({"symbol":source["symbol"],"name":item.get("name") or source["symbol"],
            "market":item.get("market") or source["symbol"].split(":",1)[0],
            "currency":source["currency"],"price":price,"previous_close":baseline,
            "change":price-baseline,"change_percent":(price/baseline-1)*100,
            "open":float(source["open"]),"high":float(source["high"]),"low":float(source["low"]),
            "volume":float(source["volume"]),"turnover":turnover,"volume_unit":source["volume_unit"],
            "as_of":as_of,"fetched_at":source["fetched_at"],
            "provider":source["provider"],"source_api":source["source_api"]})
    return rows

def published_stock_close(stock: dict, now: datetime) -> dict | None:
    """只接受已过十五分钟且达到当日收盘时刻的同一证券记录。"""
    from app.modules.quotes.session_selection import _mover_session_rows

    market = "HKEX" if stock["symbol"].startswith("HKEX:") else "CN"
    _, published, _ = market_rows([stock], market, now)
    _, closes = _mover_session_rows(published, market, now)
    return next((row for row in closes if row["symbol"] == stock["symbol"]), None)


def market_rows(universe,market,now,*,closing_only=False):
    """返回同一交易日行情，并使用通过延迟校验的日 K 补齐收盘样本。"""
    from app.modules.quotes.session_selection import _mover_session_rows
    representative="HKEX:00700" if market=="HKEX" else "SSE:600519"
    close_day,close_rows=_mover_session_rows(universe,market,now)
    meta={"snapshot_mode":"close","quote_as_of":max((str(q["as_of"]) for q in close_rows),default=None),
          "quote_from":None,"snapshot_started_at":None,"snapshot_finished_at":None,"published_at":None,"universe_count":len(universe),"snapshot_stale":False,"daily_close_fill_count":0}
    target=close_day if closing_only else datetime.fromisoformat(session_context(representative,now-DELAY)["session_date"]).date()
    batch=None if closing_only else latest_published('HKEX' if market=='HKEX' else 'CN',target,now)
    if batch and (close_day<target or len(close_rows)<batch["row_count"]):
        universe_symbols={q["symbol"] for q in universe}
        rows=[q for q in batch["payload"] if q.get("symbol") in universe_symbols]
        # Defense in depth: only explicitly zoned valid timestamps at least 15 minutes old.
        rows=[{**q,"volume_unit":q.get("volume_unit","share")} for q in rows if datetime.fromisoformat(q["as_of"]).astimezone(SHANGHAI).date()==target
              and datetime.fromisoformat(q["as_of"])<=now-DELAY]
        if rows:
            # During lunch/overnight the last observation is expected to stop changing.
            effective=now-DELAY
            row_times=[datetime.fromisoformat(q["as_of"]).astimezone(SHANGHAI) for q in rows]
            quote_as_of=max(row_times)
            close_at=session_close_at(representative,target.isoformat())
            stale=(effective>=close_at and quote_as_of<close_at) or (
                quote_market_status(representative,effective)=="open"
                and effective-quote_as_of>timedelta(minutes=30 if market=="HKEX" else 15)
            )
            mode="close" if market!="HKEX" and quote_as_of>=session_close_at(representative,target.isoformat()) else "intraday_delayed"
            return target,rows,{"snapshot_mode":mode,"quote_as_of":quote_as_of.isoformat(),
             "quote_from":min(row_times).isoformat(),"snapshot_started_at":batch["started_at"].isoformat(),"snapshot_finished_at":batch["finished_at"].isoformat(),
             "published_at":batch["publish_at"].isoformat(),"universe_count":len(universe),"snapshot_stale":stale}
    if close_day==target:
        filled=_daily_close_rows(universe,market,target,now,{item["symbol"] for item in close_rows})
        if filled:
            close_rows.extend(filled)
            row_times=[datetime.fromisoformat(str(item["as_of"]).replace("Z","+00:00")) for item in close_rows]
            meta.update(quote_as_of=max(row_times).isoformat(),quote_from=min(row_times).isoformat(),
                        daily_close_fill_count=len(filled))
    meta["snapshot_stale"]=not close_rows or close_day<target
    return close_day,close_rows,meta
