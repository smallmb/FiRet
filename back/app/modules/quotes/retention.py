"""管理短期分钟行情的交易日保留窗口。"""

from datetime import date, datetime

from sqlalchemy import delete

from app.modules.quotes.models import AStockIntradayBar, HKStockIntradayBar
from app.modules.quotes.snapshot_model import snapshot
from app.modules.quotes.trading_calendar import SHANGHAI, _calendar
from app.platform.database import get_session_factory

MAX_DELAYED_SNAPSHOTS_PER_SESSION = 30


def session_cutoff(market: str, now: datetime | None = None, keep_sessions: int = 3) -> date:
    """返回保留最近若干个交易日数据时的最早交易日期。"""
    if market not in {"CN", "HKEX"}:
        raise ValueError("不支持的市场")
    if keep_sessions < 1:
        raise ValueError("保留交易日数量必须大于零")

    current = (now or datetime.now(SHANGHAI)).astimezone(SHANGHAI)
    calendar = _calendar(market)
    today = current.date().isoformat()
    if calendar.is_session(today):
        anchor = calendar.date_to_session(today, direction="none")
        opening = calendar.session_open(anchor).to_pydatetime().astimezone(SHANGHAI)
        if current < opening:
            anchor = calendar.previous_session(anchor)
    else:
        anchor = calendar.date_to_session(today, direction="previous")

    for _ in range(keep_sessions - 1):
        anchor = calendar.previous_session(anchor)
    return anchor.date()


def prune_short_term_intraday_data(now: datetime | None = None, keep_sessions: int = 3) -> dict[str, int | str]:
    """清理股票分钟线和全市场延迟快照，只保留各市场最近的交易日窗口。"""
    cutoffs = {
        "CN": session_cutoff("CN", now, keep_sessions),
        "HKEX": session_cutoff("HKEX", now, keep_sessions),
    }
    counts: dict[str, int | str] = {
        "cn_cutoff": cutoffs["CN"].isoformat(),
        "hkex_cutoff": cutoffs["HKEX"].isoformat(),
    }
    with get_session_factory()() as session, session.begin():
        counts["a_stock_bars"] = session.execute(
            delete(AStockIntradayBar).where(AStockIntradayBar.trade_date < cutoffs["CN"])
        ).rowcount or 0
        counts["hk_stock_bars"] = session.execute(
            delete(HKStockIntradayBar).where(HKStockIntradayBar.trade_date < cutoffs["HKEX"])
        ).rowcount or 0
        counts["cn_snapshots"] = session.execute(
            delete(snapshot).where(snapshot.c.market == "CN", snapshot.c.trade_date < cutoffs["CN"])
        ).rowcount or 0
        counts["hkex_snapshots"] = session.execute(
            delete(snapshot).where(snapshot.c.market == "HKEX", snapshot.c.trade_date < cutoffs["HKEX"])
        ).rowcount or 0
    return counts


def prune_delayed_snapshots(market: str, now: datetime | None = None, keep_sessions: int = 3) -> int:
    """保留三个交易日及每个交易日最近三十批分钟级延迟快照。"""
    from sqlalchemy import func, select

    cutoff = session_cutoff(market, now, keep_sessions)
    with get_session_factory()() as session, session.begin():
        removed = session.execute(
            delete(snapshot).where(snapshot.c.market == market, snapshot.c.trade_date < cutoff)
        ).rowcount or 0
        ranked = select(
            snapshot.c.batch_id,
            func.row_number().over(
                partition_by=snapshot.c.trade_date,
                order_by=snapshot.c.finished_at.desc(),
            ).label("session_rank"),
        ).where(
            snapshot.c.market == market,
            snapshot.c.trade_date >= cutoff,
        ).subquery()
        removed += session.execute(
            delete(snapshot).where(
                snapshot.c.market == market,
                snapshot.c.batch_id.in_(
                    select(ranked.c.batch_id).where(
                        ranked.c.session_rank > MAX_DELAYED_SNAPSHOTS_PER_SESSION
                    )
                ),
            )
        ).rowcount or 0
        return removed
