"""用短期文件共享前端正在观看的证券，供独立采集进程优先处理。"""

import re
import time
from pathlib import Path

from app.modules.instruments.codes import RETIRED_INDICES

WATCH_DIRECTORY = Path(__file__).resolve().parents[3] / "var" / "intraday-watch"
SYMBOL_PATTERN = re.compile(r"^(?:(?:SSE|SZSE|BSE|CSI):\d{6}|HKEX:[A-Z0-9]{1,12})$")


def watch_intraday(kind: str, symbol: str) -> None:
    """只登记已验证的代码，不在 Web 请求内访问上游行情。"""
    if symbol in RETIRED_INDICES or kind not in {"index", "stock"} or not SYMBOL_PATTERN.fullmatch(symbol):
        raise ValueError("分时订阅代码无效")
    WATCH_DIRECTORY.mkdir(parents=True, exist_ok=True)
    (WATCH_DIRECTORY / f"{kind}-{symbol.replace(':', '-')}.watch").touch(exist_ok=True)


def watched_symbols(kind: str | None = None) -> list[str]:
    """三分钟未收到连接心跳的订阅自动过期，避免持续采集已关闭的页面。"""
    result = []
    for path in WATCH_DIRECTORY.glob("*.watch"):
        try:
            if time.time() - path.stat().st_mtime > 180:
                path.unlink(missing_ok=True)
                continue
            _kind, raw_symbol = path.stem.split("-", 1)
            if kind is not None and _kind != kind:
                continue
            symbol = raw_symbol.replace("-", ":", 1)
            if symbol not in RETIRED_INDICES and SYMBOL_PATTERN.fullmatch(symbol):
                result.append(symbol)
        except (OSError, ValueError):
            continue
    return result
