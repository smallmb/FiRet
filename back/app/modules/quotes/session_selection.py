"""Certified closing cohort selection, shared by HTTP and collection."""
import re
from datetime import datetime
STOCK_QUOTE_DELAY_MINUTES = 15

def _mover_session_rows(items, market, now):
    """Rank one completed trading session; never promote undated or younger quotes."""
    from app.modules.quotes.trading_calendar import SHANGHAI, completed_daily_date, session_close_at
    from datetime import timedelta
    representative = "HKEX:00700" if market == "HKEX" else "SSE:600519"
    target = completed_daily_date(representative, now)
    close = session_close_at(representative, target.isoformat())
    cutoff = now.astimezone(SHANGHAI) - timedelta(minutes=15)
    valid = []
    for item in items:
        raw = str(item.get("as_of") or "")
        if not re.match(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}", raw):
            continue
        try:
            stamp = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            stamp = stamp.replace(tzinfo=SHANGHAI) if stamp.tzinfo is None else stamp.astimezone(SHANGHAI)
            if stamp.date() == target and close <= stamp <= cutoff:
                valid.append(item)
        except (TypeError, ValueError):
            continue
    return target, valid
