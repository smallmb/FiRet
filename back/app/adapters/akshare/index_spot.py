"""解析历史指数现货报文，已停用网络请求。"""
import re
from datetime import datetime


from app.adapters.akshare.normalize import _index_records
from app.modules.instruments.codes import INDEX_SYMBOLS
from app.modules.quotes.trading_calendar import SHANGHAI

TICKERS = {("sh" if symbol.startswith("SSE:") else "sz") + code
           for code, symbol in INDEX_SYMBOLS.items() if symbol.startswith(("SSE:", "SZSE:"))}


def parse_index_spot(text: str) -> list[dict]:
    """校验交易所、代码和行情时间，指数成交量按手保留，成交额转元。"""
    rows = []
    for ticker, body in re.findall(r'v_((?:sh|sz)\d{6})="([^"]*)"', text):
        fields = body.split("~")
        if len(fields) < 38 or ticker not in TICKERS or fields[2] != ticker[2:]:
            continue
        try:
            stamp = datetime.strptime(fields[30], "%Y%m%d%H%M%S").replace(tzinfo=SHANGHAI)
            rows.append({"code": fields[2], "name": fields[1], "price": float(fields[3]),
                         "datetime": stamp.isoformat(), "change": float(fields[31]),
                         "change_percent": float(fields[32]), "volume": float(fields[36]),
                         "turnover": float(fields[37]) * 10000})
        except ValueError:
            continue
    return _index_records(rows, "CN")
