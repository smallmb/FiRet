"""对分市场行情表执行批量写入和统一只读查询。"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import logging
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.platform.database import get_session_factory
from app.modules.instruments.codes import RETIRED_INDICES
from app.platform.sync_log_model import SyncLog
from app.modules.market_analysis.community_model import CommunityTrend
from app.modules.quotes.models import AStockDailyBar, AStockQuote, HKIndexDailyBar, HKIndexQuote, HKStockDailyBar, HKStockQuote, MainlandIndexDailyBar, MainlandIndexQuote
from app.modules.instruments.exchange_models import AStockDimension, HKIndexDimension, HKStockDimension, MainlandIndexDimension
from app.modules.instruments.repository import upsert_instruments


def _decimal(value: Any) -> Decimal:
    """将行情数字转换为数据库定点数。"""
    try:
        return Decimal(str(value or 0))
    except Exception:
        return Decimal(0)


LOGGER = logging.getLogger(__name__)


def _valid_number(value: Any, *, positive: bool = False, nonnegative: bool = False) -> bool:
    try:
        number = Decimal(str(value))
        return number.is_finite() and (not positive or number > 0) and (not nonnegative or number >= 0)
    except (InvalidOperation, ValueError, TypeError):
        return False


def _unique_rows(rows: list[dict[str, Any]], keys: tuple[str, ...]) -> list[dict[str, Any]]:
    """PostgreSQL cannot update a conflict key twice in one INSERT."""
    result = {}
    for row in rows:
        result[tuple(row[key] for key in keys)] = row
    return list(result.values())


def _validated_quotes(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    valid = []
    for item in items:
        if not item.get("symbol") or not item.get("market") or not _valid_number(item.get("price"), positive=True):
            continue
        if any(item.get(key) is not None and not _valid_number(item[key], nonnegative=True)
               for key in ("volume", "turnover")):
            continue
        if any(item.get(key) is not None and not _valid_number(item[key])
               for key in ("change", "change_percent", "open", "high", "low", "previous_close")):
            continue
        valid.append(item)
    unique = _unique_rows(valid, ("symbol",))
    if len(unique) != len(items):
        LOGGER.warning("Rejected or deduplicated %s quote rows", len(items) - len(unique))
    return unique


def _chunks(items: list[dict[str, Any]], size: int = 800) -> list[list[dict[str, Any]]]:
    """将批量写入拆成较小的数据块。"""
    return [items[offset:offset + size] for offset in range(0, len(items), size)]


def _upsert(
    session: Any,
    model: type,
    rows: list[dict[str, Any]],
    conflict_fields: tuple[str, ...],
    update_fields: tuple[str, ...],
    protected_symbols: list[str] | None = None,
) -> None:
    """按给定唯一键批量插入或更新行情记录。"""
    for chunk in _chunks(_unique_rows(rows, conflict_fields)):
        statement = pg_insert(model).values(chunk)
        session.execute(statement.on_conflict_do_update(
            index_elements=[getattr(model, field) for field in conflict_fields],
            set_={field: (func.coalesce(getattr(statement.excluded,field),getattr(model,field))
                          if field in ("volume","turnover") and "trade_date" in conflict_fields
                          else getattr(statement.excluded, field)) for field in update_fields},
            # 无交易时间的新快照不能覆盖已经成对保存的价格和完整交易时点。
            where=or_(model.symbol.not_in(protected_symbols),
                      statement.excluded.as_of.op("~")(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}"), model.as_of.is_(None),
                      ~model.as_of.op("~")(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}"))
            if protected_symbols else None,
        ))


def _stock_models(market: str) -> tuple[type, type, type]:
    """根据股票市场返回对应的维度、报价和日 K 表。"""
    if market == "HKEX":
        return HKStockDimension, HKStockQuote, HKStockDailyBar
    return AStockDimension, AStockQuote, AStockDailyBar


def _index_models(market: str) -> tuple[type, type, type]:
    """根据指数市场返回对应的维度、报价和日 K 表。"""
    if market == "HKEX":
        return HKIndexDimension, HKIndexQuote, HKIndexDailyBar
    return MainlandIndexDimension, MainlandIndexQuote, MainlandIndexDailyBar


def _stock_market_from_symbol(symbol: str) -> str:
    """从系统代码判断股票属于 A 股还是港股。"""
    return "HKEX" if symbol.startswith("HKEX:") else symbol.split(":", 1)[0]


def _index_market_from_symbol(symbol: str) -> str:
    """从系统代码判断指数属于大陆还是香港。"""
    return "HKEX" if symbol.startswith("HKEX:") else symbol.split(":", 1)[0]


def _stock_dimension_row(item: dict[str, Any], provider: str, now: datetime) -> dict[str, Any]:
    """将标准化股票行情转换为对应市场的维度记录。"""
    exchange = {
        "SSE": "上海证券交易所",
        "SZSE": "深圳证券交易所",
        "BSE": "北京证券交易所",
        "HKEX": "香港交易所",
    }.get(item["market"], item["market"])
    return {
        "symbol": item["symbol"],
        "code": item["code"],
        "market": item["market"],
        "name": item["name"],
        "exchange": exchange,
        "currency": item["currency"],
        "is_active": True,
        "source": provider,
        "fetched_at": now,
    }


def _index_dimension_row(item: dict[str, Any], provider: str, now: datetime) -> dict[str, Any]:
    """将标准化指数行情转换为对应市场的维度记录。"""
    return {
        "symbol": item["symbol"],
        "code": item["code"],
        "market": item["market"],
        "name": item["name"],
        "display_name": item.get("display_name"),
        "category": item.get("category"),
        "currency": item["currency"],
        "source": provider,
        "fetched_at": now,
    }


def _quote_row(item: dict[str, Any], provider: str, source_api: str, now: datetime) -> dict[str, Any]:
    """将标准化行情转换为股票或指数的报价事实记录。"""
    row = {
        "symbol": item["symbol"],
        "as_of": item.get("as_of"),
        "price": _decimal(item["price"]),
        "change": _decimal(item.get("change")),
        "change_percent": _decimal(item.get("change_percent")),
        "volume": _decimal(item.get("volume")),
        "turnover": _decimal(item.get("turnover")),
        "provider": provider,
        "source_api": source_api,
        "fetched_at": now,
    }
    if "open" in item:
        row.update({
            "open": _decimal(item["open"]) if item.get("open") is not None else None,
            "high": _decimal(item["high"]) if item.get("high") is not None else None,
            "low": _decimal(item["low"]) if item.get("low") is not None else None,
            "previous_close": _decimal(item["previous_close"]) if item.get("previous_close") is not None else None,
            "volume_unit": item.get("volume_unit", "share"),
        })
    return row


def _bar_row(
    symbol: str,
    bar: dict[str, Any],
    *,
    currency: str,
    provider: str,
    source_api: str,
    now: datetime,
    adjust_mode: str | None = None,
    volume_unit: str = "share",
) -> dict[str, Any] | None:
    """将来源 K 线转换为对应市场的日线事实记录。"""
    try:
        trade_date = date.fromisoformat(str(bar["time"])[:10])
    except (KeyError, ValueError, TypeError):
        return None
    if any(not _valid_number(bar.get(key), positive=True) for key in ("open", "high", "low", "close")):
        return None
    if any(bar.get(key) is not None and not _valid_number(bar[key], nonnegative=True)
           for key in ("volume", "turnover")):
        return None
    row = {
        "symbol": symbol,
        "trade_date": trade_date,
        "open": _decimal(bar["open"]),
        "high": _decimal(bar["high"]),
        "low": _decimal(bar["low"]),
        "close": _decimal(bar["close"]),
        "volume": None if symbol.startswith("HKEX:") and adjust_mode is None and bar.get("volume") is None else _decimal(bar.get("volume")),
        "turnover": None if symbol.startswith("HKEX:") and adjust_mode is not None and bar.get("turnover") is None else _decimal(bar.get("turnover")),
        "currency": currency,
        "provider": provider,
        "source_api": source_api,
        "fetched_at": now,
    }
    if adjust_mode is not None:
        row.update({"adjust_mode": adjust_mode, "volume_unit": volume_unit})
    return row


def save_quotes(items: list[dict[str, Any]], provider: str, source_api: str) -> int:
    """按 A 股和港股维度及报价事实分别批量更新股票行情。"""
    from app.modules.quotes.watch import watched_symbols

    items = _validated_quotes(items)
    now = datetime.now(timezone.utc)
    groups: dict[str, list[dict[str, Any]]] = {"CN": [], "HKEX": []}
    for item in items:
        groups["HKEX" if item["market"] == "HKEX" else "CN"].append(item)
    factory = get_session_factory()
    with factory() as session, session.begin():
        # 仅保护仍在定期采集的股票，退出名单和观看范围后恢复整组报价更新。
        protected = set(session.scalars(select(CommunityTrend.symbol)).all()) | set(watched_symbols())
        for market, group in groups.items():
            if not group:
                continue
            market_protected = set(protected)
            if market == "CN" and len(group) >= 1000:
                # 全市场快照没有逐股行情时点时，保护沪深榜单标的，等待带时点报价更新。
                mover_universe = [item for item in group if item.get("market") in {"SSE", "SZSE"}]
                gainers = sorted(
                    (item for item in mover_universe if float(item.get("change_percent") or 0) > 0),
                    key=lambda item: float(item.get("change_percent") or 0), reverse=True,
                )[:6]
                losers = sorted(
                    (item for item in mover_universe if float(item.get("change_percent") or 0) < 0),
                    key=lambda item: float(item.get("change_percent") or 0),
                )[:6]
                market_protected.update(item["symbol"] for item in (*gainers, *losers))
            dimension_model, quote_model, _ = _stock_models(market)
            dimensions = [_stock_dimension_row(item, provider, now) for item in group]
            quotes = [_quote_row(item, provider, source_api, now) for item in group]
            _upsert(
                session, dimension_model, dimensions, ("symbol",),
                ("code", "market", "name", "exchange", "currency", "source", "fetched_at"),
            )
            upsert_instruments(session, dimensions, "stock", provider, now)
            _upsert(
                session, quote_model, quotes, ("symbol",),
                ("as_of", "price", "change", "change_percent", "open", "high", "low", "previous_close",
                 "volume", "volume_unit", "turnover", "provider", "source_api", "fetched_at"),
                protected_symbols=sorted(market_protected),
            )
    return len(items)


def save_indices(items: list[dict[str, Any]], provider: str, source_api: str) -> int:
    """按大陆指数和香港指数维度及报价事实分别批量更新行情。"""
    items = _validated_quotes(items)
    now = datetime.now(timezone.utc)
    groups: dict[str, list[dict[str, Any]]] = {"CN": [], "HKEX": []}
    for item in items:
        groups["HKEX" if item["market"] == "HKEX" else "CN"].append(item)
    factory = get_session_factory()
    with factory() as session, session.begin():
        for market, group in groups.items():
            if not group:
                continue
            dimension_model, quote_model, _ = _index_models(market)
            dimensions = [_index_dimension_row(item, provider, now) for item in group]
            quotes = [_quote_row(item, provider, source_api, now) for item in group]
            _upsert(
                session, dimension_model, dimensions, ("symbol",),
                ("code", "market", "name", "currency", "source", "fetched_at"),
            )
            upsert_instruments(session, dimensions, "index", provider, now)
            _upsert(
                session, quote_model, quotes, ("symbol",),
                ("as_of", "price", "change", "change_percent", "volume", "turnover", "provider", "source_api", "fetched_at"),
            )
    return len(items)


def save_index_dimensions(items: list[dict[str, Any]], provider: str, source_api: str) -> int:
    """保存已选指数目录，即使该指数暂时没有现货报价。"""
    now = datetime.now(timezone.utc)
    groups: dict[str, list[dict[str, Any]]] = {"CN": [], "HKEX": []}
    for item in items:
        groups["HKEX" if item["market"] == "HKEX" else "CN"].append(item)
    with get_session_factory()() as session, session.begin():
        for market, group in groups.items():
            if not group:
                continue
            dimension_model = _index_models(market)[0]
            rows = [_index_dimension_row(item, provider, now) for item in group]
            for row in rows:
                row["source"] = f"{provider} · {source_api}"
            _upsert(
                session, dimension_model, rows, ("symbol",),
                ("code", "market", "name", "display_name", "category", "currency", "source", "fetched_at"),
            )
            upsert_instruments(session, rows, "index", provider, now)
    return len(items)


def _stock_seed(symbol: str, provider: str, now: datetime) -> dict[str, Any] | None:
    """行情源不可用时为独立历史回填创建最小股票维度。"""
    market, separator, code = symbol.partition(":")
    exchanges = {
        "SSE": ("上海证券交易所", "CNY"),
        "SZSE": ("深圳证券交易所", "CNY"),
        "BSE": ("北京证券交易所", "CNY"),
        "HKEX": ("香港交易所", "HKD"),
    }
    if not separator or market not in exchanges or not code:
        return None
    exchange, currency = exchanges[market]
    if market == "HKEX":
        from app.modules.instruments.codes import _stock_currency
        currency = _stock_currency(market, code)
    return {
        "symbol": symbol, "code": code, "market": market, "name": code,
        "exchange": exchange, "currency": currency, "is_active": True,
        "source": f"{provider} · 历史K线主数据", "fetched_at": now,
    }


def _index_seed(symbol: str, provider: str, now: datetime) -> dict[str, Any] | None:
    """指数现货缺失时为历史回填创建最小指数维度。"""
    market, separator, code = symbol.partition(":")
    if not separator or market not in {"SSE", "SZSE", "BSE", "CSI", "HKEX"} or not code:
        return None
    return {
        "symbol": symbol,
        "code": code,
        "market": market,
        "name": code,
        "category": None,
        "currency": "HKD" if market == "HKEX" else "CNY",
        "source": f"{provider} · 历史K线主数据",
        "fetched_at": now,
    }


def save_stock_bars(
    symbol: str,
    bars: list[dict[str, Any]],
    *,
    adjust_mode: str,
    currency: str,
    provider: str,
    source_api: str,
    missing_only: bool = False,
) -> int:
    """按股票所属市场、交易日和复权口径写入日 K。"""
    now = datetime.now(timezone.utc)
    market = _stock_market_from_symbol(symbol)
    dimension_model, _, daily_model = _stock_models(market)
    rows = [row for bar in bars if (row := _bar_row(
        symbol, bar, currency=currency, provider=provider, source_api=source_api,
        now=now, adjust_mode=adjust_mode,
    )) is not None]
    rows = _unique_rows(rows, ("symbol", "trade_date", "adjust_mode"))
    if not rows:
        return 0
    seed = _stock_seed(symbol, provider, now)
    factory = get_session_factory()
    with factory() as session, session.begin():
        if seed:
            session.execute(pg_insert(dimension_model).values(seed).on_conflict_do_nothing(index_elements=[dimension_model.symbol]))
            dimension = session.get(dimension_model, symbol)
            if dimension:
                upsert_instruments(session, [{
                    "symbol": dimension.symbol, "market": dimension.market, "name": dimension.name,
                    "currency": dimension.currency, "is_active": getattr(dimension, "is_active", True),
                    "source": dimension.source, "fetched_at": dimension.fetched_at,
                }], "stock", provider, now)
        if missing_only:
            # 启动恢复只补缺口，不覆盖收盘任务保存的成交额和来源。
            stmt = pg_insert(daily_model).values(rows).on_conflict_do_nothing(
                index_elements=[daily_model.symbol, daily_model.trade_date, daily_model.adjust_mode],
            ).returning(daily_model.symbol)
            return len(session.execute(stmt).all())
        _upsert(
            session, daily_model, rows, ("symbol", "trade_date", "adjust_mode"),
            ("open", "high", "low", "close", "volume", "turnover", "currency", "volume_unit", "provider", "source_api", "fetched_at"),
        )
    return len(rows)


def fill_stock_daily_from_snapshots(items, provider, source_api):
    """Insert only absent completed daily bars, never replace official history."""
    from collections import defaultdict
    groups = defaultdict(list)
    now = datetime.now(timezone.utc)
    for item in items:
        symbol = item["symbol"]
        row = _bar_row(symbol, {"time":item["as_of"],"open":item.get("open"),
                       "high":item.get("high"),"low":item.get("low"),"close":item.get("price"),
                       "volume":item.get("volume"),"turnover":item.get("turnover")},
                       currency=item["currency"], provider=provider, source_api=source_api,
                       now=now, adjust_mode="none")
        if row is not None and row["low"] <= min(row["open"],row["close"]) <= max(row["open"],row["close"]) <= row["high"]:
            groups[_stock_market_from_symbol(symbol)].append(row)
    total = 0
    with get_session_factory()() as session, session.begin():
        for market,rows in groups.items():
            model = _stock_models(market)[2]
            for batch in _chunks(_unique_rows(rows,("symbol","trade_date","adjust_mode"))):
                stmt = pg_insert(model).values(batch).on_conflict_do_nothing(
                    index_elements=[model.symbol,model.trade_date,model.adjust_mode]).returning(model.symbol)
                total += len(session.execute(stmt).all())
    return total


def save_index_bars(
    symbol: str,
    bars: list[dict[str, Any]],
    *,
    currency: str,
    provider: str,
    source_api: str,
    missing_only: bool = False,
) -> int:
    """按大陆指数或香港指数及交易日写入日 K。"""
    now = datetime.now(timezone.utc)
    market = _index_market_from_symbol(symbol)
    dimension_model, _, daily_model = _index_models(market)
    rows = [row for bar in bars if (row := _bar_row(
        symbol, bar, currency=currency, provider=provider, source_api=source_api, now=now,
    )) is not None]
    rows = _unique_rows(rows, ("symbol", "trade_date"))
    if not rows:
        return 0
    seed = _index_seed(symbol, provider, now)
    factory = get_session_factory()
    with factory() as session, session.begin():
        if seed:
            session.execute(pg_insert(dimension_model).values(seed).on_conflict_do_nothing(index_elements=[dimension_model.symbol]))
            dimension = session.get(dimension_model, symbol)
            if dimension:
                upsert_instruments(session, [{
                    "symbol": dimension.symbol, "market": dimension.market, "name": dimension.name,
                    "currency": dimension.currency, "source": dimension.source,
                    "fetched_at": dimension.fetched_at,
                }], "index", provider, now)
        if missing_only:
            # 补采与正常收盘任务并行时，不覆盖已有的交易日记录。
            stmt = pg_insert(daily_model).values(rows).on_conflict_do_nothing(
                index_elements=[daily_model.symbol, daily_model.trade_date],
            ).returning(daily_model.symbol)
            return len(session.execute(stmt).all())
        _upsert(
            session, daily_model, rows, ("symbol", "trade_date"),
            ("open", "high", "low", "close", "volume", "turnover", "currency", "provider", "source_api", "fetched_at"),
        )
    return len(rows)


def _quote_dict(dimension: Any, quote: Any) -> dict[str, Any]:
    """将证券维度与报价事实转换为统一 API 格式。"""
    return {
        "code": dimension.code,
        "symbol": dimension.symbol,
        "name": dimension.name,
        "market": dimension.market,
        "sector": getattr(dimension, "sector", None),
        "industry": getattr(dimension, "industry", None),
        "price": float(quote.price),
        "change": float(quote.change),
        "change_percent": float(quote.change_percent),
        "volume": float(quote.volume),
        "volume_unit": getattr(quote, "volume_unit", "share"),
        "turnover": float(quote.turnover),
        "open": float(quote.open) if getattr(quote, "open", None) is not None else None,
        "high": float(quote.high) if getattr(quote, "high", None) is not None else None,
        "low": float(quote.low) if getattr(quote, "low", None) is not None else None,
        "previous_close": float(quote.previous_close) if getattr(quote, "previous_close", None) is not None else None,
        "currency": dimension.currency,
        "as_of": quote.as_of,
        "provider": quote.provider,
        "source_api": quote.source_api,
        "fetched_at": quote.fetched_at,
    }


def _get_quote_rows(dimension_model: type, quote_model: type, market: str | None = None,
                    symbols: list[str] | None = None) -> list[dict[str, Any]]:
    """从一组维度表和报价事实表读取标准化报价；整市场查询自动排除已退市/停用证券。"""
    statement = select(dimension_model, quote_model).join(quote_model, quote_model.symbol == dimension_model.symbol)
    if market and hasattr(dimension_model, "market"):
        statement = statement.where(dimension_model.market == market)
    if symbols is not None:
        statement = statement.where(dimension_model.symbol.in_(symbols))
    else:
        if hasattr(dimension_model, "is_active"):
            statement = statement.where(dimension_model.is_active.is_(True))
        if hasattr(dimension_model, "is_delisted"):
            statement = statement.where(dimension_model.is_delisted.is_(False))
    statement = statement.order_by(dimension_model.code)
    with get_session_factory()() as session:
        return [_quote_dict(dimension, quote) for dimension, quote in session.execute(statement).all()]


def get_quotes(market: str) -> list[dict[str, Any]]:
    """从 A 股或港股事实表读取最近报价，并维持原有 API 协议。"""
    if market == "HKEX":
        return _get_quote_rows(HKStockDimension, HKStockQuote)
    if market == "CN":
        rows = _get_quote_rows(AStockDimension, AStockQuote)
    else:
        rows = _get_quote_rows(AStockDimension, AStockQuote, market)
    return sorted(rows, key=lambda item: item["code"])


def get_quotes_for_symbols(symbols: list[str]) -> list[dict[str, Any]]:
    """批量读取卡片对应的股票，避免每次刷新扫描全市场报价。"""
    result = []
    for dimension, quotes, hong_kong in ((AStockDimension, AStockQuote, False), (HKStockDimension, HKStockQuote, True)):
        selected = [symbol for symbol in symbols if symbol.startswith("HKEX:") == hong_kong]
        if selected:
            result.extend(_get_quote_rows(dimension, quotes, symbols=selected))
    return result


def get_quote(symbol: str) -> dict[str, Any] | None:
    """读取一只 A 股或港股的最新报价。"""
    dimension_model, quote_model, _ = _stock_models(_stock_market_from_symbol(symbol))
    statement = select(dimension_model, quote_model).join(
        quote_model, quote_model.symbol == dimension_model.symbol,
    ).where(dimension_model.symbol == symbol)
    with get_session_factory()() as session:
        row = session.execute(statement).first()
        return _quote_dict(*row) if row else None


def get_stock_dimension(symbol: str) -> dict[str, Any] | None:
    """读取股票维度资料，使无报价时也能取得名称与当前板块行业。"""
    dimension_model, _, _ = _stock_models(_stock_market_from_symbol(symbol))
    with get_session_factory()() as session:
        dimension = session.get(dimension_model, symbol)
        if not dimension:
            return None
        return {
            "code": dimension.code,
            "symbol": dimension.symbol,
            "name": dimension.name,
            "market": dimension.market,
            "exchange": dimension.exchange,
            "currency": dimension.currency,
            "sector": dimension.sector,
            "industry": dimension.industry,
        }


def _index_quote_dict(dimension: Any, quote: Any) -> dict[str, Any]:
    """将指数维度与报价事实转换为统一 API 格式。"""
    return {
        "code": dimension.code,
        "symbol": dimension.symbol,
        "name": dimension.display_name or dimension.name,
        "source_name": dimension.name,
        "market": dimension.market,
        "category": dimension.category,
        "price": float(quote.price),
        "change": float(quote.change),
        "change_percent": float(quote.change_percent),
        "volume": float(quote.volume),
        "turnover": float(quote.turnover),
        "currency": dimension.currency,
        "as_of": quote.as_of,
        "provider": quote.provider,
        "source_api": quote.source_api,
        "fetched_at": quote.fetched_at,
    }


def _get_index_rows(dimension_model: type, quote_model: type, market: str | None = None) -> list[dict[str, Any]]:
    """从一组指数维度表和报价事实表读取标准化报价。"""
    statement = select(dimension_model, quote_model).join(quote_model, quote_model.symbol == dimension_model.symbol)
    if market:
        statement = statement.where(dimension_model.market == market)
    statement = statement.order_by(dimension_model.code)
    with get_session_factory()() as session:
        return [_index_quote_dict(index, quote) for index, quote in session.execute(statement).all()]


def reconcile_index_quote(quote: dict, daily: list[dict], minute: dict | None, now: datetime) -> dict:
    """盘中使用有时间戳的分钟值；休市优先完整日线，不把旧盘中快照当昨收。"""
    from app.modules.quotes.trading_calendar import session_context, session_close_at

    context = session_context(quote["symbol"], now)
    closed = context["display_mode"] == "previous_session" or (
        context["market_close_at"] and now >= datetime.fromisoformat(context["market_close_at"]))
    completed = [row for row in daily if row["time"] <= context["session_date"]
                 and (row["time"] < now.date().isoformat() or closed)]
    closing = completed[0] if completed else None
    if closed and closing and closing["time"] == context["session_date"]:
        chosen, kind = closing, "close"
    elif minute and (not closed or not closing or minute["time"][:10] > closing["time"]):
        chosen, kind = minute, "intraday"
    elif closing:
        observed = quote.get("as_of") or quote.get("fetched_at")
        observed = datetime.fromisoformat(observed.replace("Z", "+00:00")) if isinstance(observed, str) else observed
        if observed and observed.tzinfo is None:
            observed = observed.replace(tzinfo=timezone.utc)
        if not closed and observed and observed.astimezone(now.tzinfo).date() == now.date():
            return {**quote, "as_of": observed, "quote_kind": "snapshot", "quote_date": observed.date().isoformat()}
        chosen, kind = closing, "close"
    else:
        observed = quote.get("as_of") or quote.get("fetched_at")
        return {**quote, "as_of": observed, "quote_kind": "snapshot"}
    trade_day = chosen["time"][:10]
    previous = next((row["close"] for row in completed if row["time"] < trade_day), None)
    price = chosen["close"]
    timestamp = session_close_at(quote["symbol"], trade_day).isoformat() if kind == "close" else chosen["time"]
    return {**quote, **{key: chosen[key] for key in ("provider", "source_api", "fetched_at", "volume", "turnover") if key in chosen},
            "price": price, "previous_close": previous,
            "change": price - previous if previous else None,
            "change_percent": (price / previous - 1) * 100 if previous else None,
            "as_of": timestamp, "quote_kind": kind, "quote_date": trade_day}


def get_indices(market: str) -> list[dict[str, Any]]:
    """从大陆或香港独立指数事实表读取最近报价。"""
    if market == "HKEX":
        rows = _get_index_rows(HKIndexDimension, HKIndexQuote)
    elif market == "CN":
        rows = _get_index_rows(MainlandIndexDimension, MainlandIndexQuote)
    else:
        rows = _get_index_rows(MainlandIndexDimension, MainlandIndexQuote, market)
    # 已下线指数仅保留数据库历史，不参与报价计算。
    rows = [row for row in rows if row["symbol"] not in RETIRED_INDICES]
    from app.modules.quotes.intraday_repository import SHANGHAI, _intraday_model, shanghai_now
    from app.modules.quotes.trading_calendar import observed_quote_age, quote_market_status, session_context

    now = shanghai_now()
    with get_session_factory()() as session:
        for position, quote in enumerate(rows):
            daily_model = _index_models(_index_market_from_symbol(quote["symbol"]))[2]
            daily_rows = session.scalars(select(daily_model).where(
                daily_model.symbol == quote["symbol"], daily_model.trade_date <= now.date(),
            ).order_by(daily_model.trade_date.desc()).limit(3)).all()
            daily = [{"time": row.trade_date.isoformat(), "close": float(row.close), "volume": float(row.volume) if row.volume is not None else None,
                      "turnover": float(row.turnover) if row.turnover is not None else None, "provider": row.provider, "source_api": row.source_api,
                      "fetched_at": row.fetched_at} for row in daily_rows]
            minute_model = _intraday_model("index", quote["symbol"])
            trade_day = date.fromisoformat(session_context(quote["symbol"], now)["session_date"])
            last_minute = session.scalar(select(minute_model).where(
                minute_model.symbol == quote["symbol"], minute_model.trade_date == trade_day, minute_model.bar_time <= now,
            ).order_by(minute_model.bar_time.desc()).limit(1))
            minute = {"time": last_minute.bar_time.isoformat(), "close": float(last_minute.close), "provider": last_minute.provider,
                      "source_api": last_minute.source_api, "fetched_at": last_minute.fetched_at} if last_minute else None
            symbol = quote["symbol"]
            status = quote_market_status(symbol, now)
            age = observed_quote_age(symbol, last_minute.bar_time, now) if last_minute and status == "open" else None
            if status != "open":
                # 休市读取采集器保存的最后一次盘中观测，避免用当前时间减收盘价时点。
                day_start = datetime.combine(trade_day, datetime.min.time(), tzinfo=SHANGHAI)
                observation = session.scalar(select(SyncLog.message).where(
                    SyncLog.category == f"minute:{symbol}", SyncLog.status == "success",
                    SyncLog.completed_at >= day_start, SyncLog.completed_at < day_start + timedelta(days=1),
                    SyncLog.message.startswith("quote_age_seconds="),
                ).order_by(SyncLog.completed_at.desc()).limit(1))
                if observation:
                    age = int(observation.removeprefix("quote_age_seconds="))
                elif last_minute:
                    age = observed_quote_age(symbol, last_minute.bar_time, last_minute.fetched_at)
            rows[position] = {**reconcile_index_quote(quote, daily, minute, now),
                              "market_status": status, "quote_age_seconds": age}
    return sorted(rows, key=lambda item: (item["market"], item["code"]))


def get_bars(symbol: str, adjust_mode: str, start_date: date | None = None) -> list[dict[str, Any]]:
    """按股票市场和复权口径读取日 K，不混合 A 股与港股记录。"""
    daily_model = _stock_models(_stock_market_from_symbol(symbol))[2]
    statement = select(daily_model).where(daily_model.symbol == symbol, daily_model.adjust_mode == adjust_mode)
    if start_date:
        statement = statement.where(daily_model.trade_date >= start_date)
    statement = statement.order_by(daily_model.trade_date)
    with get_session_factory()() as session:
        return [{
            "time": row.trade_date.isoformat(), "open": float(row.open), "high": float(row.high),
            "low": float(row.low), "close": float(row.close), "volume": float(row.volume) if row.volume is not None else None,
            "volume_unit": row.volume_unit, "turnover": float(row.turnover) if row.turnover is not None else None, "currency": row.currency,
            "adjust": row.adjust_mode, "is_complete": True, "as_of": row.trade_date.isoformat(),
            "provider": row.provider, "source_api": row.source_api, "fetched_at": row.fetched_at,
        } for row in session.scalars(statement).all()]


def get_index_bars(symbol: str, start_date: date | None = None) -> list[dict[str, Any]]:
    """按指数市场和交易日期升序读取日 K。"""
    daily_model = _index_models(_index_market_from_symbol(symbol))[2]
    statement = select(daily_model).where(daily_model.symbol == symbol)
    if start_date:
        statement = statement.where(daily_model.trade_date >= start_date)
    statement = statement.order_by(daily_model.trade_date)
    with get_session_factory()() as session:
        return [{
            "time": row.trade_date.isoformat(), "open": float(row.open), "high": float(row.high),
            "low": float(row.low), "close": float(row.close), "volume": float(row.volume) if row.volume is not None else None,
            "turnover": float(row.turnover) if row.turnover is not None else None, "as_of": row.trade_date.isoformat(),
            "provider": row.provider, "source_api": row.source_api, "fetched_at": row.fetched_at,
        } for row in session.scalars(statement).all()]


def latest_stock_bar_date(symbol: str, adjust_mode: str) -> date | None:
    """读取指定股票和复权口径的最新交易日。"""
    daily_model = _stock_models(_stock_market_from_symbol(symbol))[2]
    statement = select(func.max(daily_model.trade_date)).where(
        daily_model.symbol == symbol, daily_model.adjust_mode == adjust_mode,
    )
    with get_session_factory()() as session:
        return session.scalar(statement)


def latest_index_bar_date(symbol: str) -> date | None:
    """读取指定大陆或香港指数的最新交易日。"""
    daily_model = _index_models(_index_market_from_symbol(symbol))[2]
    statement = select(func.max(daily_model.trade_date)).where(daily_model.symbol == symbol)
    with get_session_factory()() as session:
        return session.scalar(statement)


from app.platform.sync_log import log_sync
