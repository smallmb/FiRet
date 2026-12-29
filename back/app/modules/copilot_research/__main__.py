"""供 AI SDK 调用的只读工具入口。"""
from datetime import date, datetime
from decimal import Decimal
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

# 与后端入口使用同一份本机配置。
load_dotenv(Path(__file__).resolve().parents[3] / ".env")
from .data import company_financials, market_snapshot, news_events, price_data, search_instruments, search_news, stock_quote


def encode(value):
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    raise TypeError(type(value).__name__)


def main():
    request = json.load(sys.stdin)
    name, args = request["tool"], request.get("args", {})
    if name in ("web_search", "read_webpage", "search_company_news"):
        from app.adapters.web_search import SearchError, read_webpage, web_search
        try:
            if name == "web_search":
                result = web_search(args["query"], args.get("topic", "general"))
            elif name == "read_webpage":
                result = read_webpage(args["url"])
            else:
                from .data import search_company_news
                result = search_company_news(args["symbol"], args["query"], args.get("period", "1mo"))
        except SearchError as exc:
            result = {"error": str(exc)}
    elif name in ("price_history", "technical_indicators"):
        result = price_data(args["symbol"], args.get("interval", "1D"), args.get("period", "3mo"),
                            technical=name == "technical_indicators")
    elif name == "news_events":
        result = news_events(args["symbol"], args.get("period", "1mo"))
    elif name == "search_news":
        result = search_news(args["query"], args.get("period", "1mo"), args.get("symbol"))
    elif name == "search_instruments":
        result = search_instruments(args["query"])
    elif name == "stock_quote":
        result = stock_quote(args["symbol"])
    elif name == "company_financials":
        result = company_financials(args["symbol"])
    elif name == "market_snapshot":
        result = market_snapshot(market=args.get("market"))
    else:
        raise ValueError("未知研究工具")
    print(json.dumps(result, ensure_ascii=False, default=encode, allow_nan=False))


if __name__ == "__main__":
    main()
