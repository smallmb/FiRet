"""在独立进程中调用 AKShare，避免上游网络阻塞主 API 进程。"""

from __future__ import annotations

import contextlib
import json
import sys
from typing import Any, Callable


class ProviderFetchError(RuntimeError):
    """只携带来源名称和异常类型，避免把上游请求细节写入日志。"""


def _first_frame(ak: Any, candidates: list[tuple[str, Callable[[], Any]]], *,
                 start: str | None = None, end: str | None = None, target_date: str | None = None) -> tuple[Any, str]:
    """每个任务只允许一个主源，保留区间内实际返回的有效行情。"""
    if len(candidates) != 1:
        raise ProviderFetchError("每个行情任务必须且只能指定一个来源")
    provider, request = candidates[0]
    try:
        frame = request()
        if frame is None or frame.empty:
            raise ValueError("empty")
        if target_date:
            import pandas as pd
            col=next((k for k in ("时间","day","datetime","time","date") if k in frame.columns),None)
            if col is None:raise ValueError("missing minute time")
            days=pd.to_datetime(frame[col],errors="coerce").dt.strftime("%Y-%m-%d")
            frame=frame.loc[days==target_date].copy()
            if frame.empty:raise ValueError("stale minute session")
        if start is None or end is None:
            return frame, provider
        import pandas as pd
        dates = next((key for key in ("date", "日期", "时间", "datetime", "time")
                      if key in frame.columns), None)
        if dates is None:
            raise ValueError("missing trade date")
        day = pd.to_datetime(frame[dates], errors="coerce").dt.strftime("%Y%m%d")
        valid = day.between(start, end)
        for names in (("open","开盘"),("high","最高"),("low","最低"),("close","收盘","latest")):
            col = next((key for key in names if key in frame.columns), None)
            if col is None:
                raise ValueError("missing OHLC")
            values = pd.to_numeric(frame[col],errors="coerce")
            valid &= values.gt(0) & values.lt(float("inf"))
        frame = frame.loc[valid].copy()
        if frame.empty:
            raise ValueError("empty interval")
        return frame, provider
    except Exception as error:
        raise ProviderFetchError(f"{provider}:{type(error).__name__}") from error


def _request_frame(task: str, arguments: dict[str, Any]) -> tuple[Any, str]:
    """只允许执行代码内列出的行情任务与 AKShare 接口。"""
    import akshare as ak

    if task in {"index_bars_minute_cn", "stock_bars_minute", "quotes_cn", "quotes_hk", "stock_bars", "index_bars_cn", "index_bars_hk"}:
        import time as _time
        import requests

        # 批量脚本会复用同一进程，避免每个证券都嵌套一次超时包装。
        original_request = getattr(requests.Session.request, "_firet_original", requests.Session.request)

        def bounded_request(session, method, url, **kwargs):
            """限制主源单次请求时长，并对瞬时 TLS/连接抖动做有界退避重试。"""
            kwargs.setdefault("timeout", 20)
            transient = (
                requests.exceptions.SSLError,
                requests.exceptions.ConnectionError,
                requests.exceptions.Timeout,
            )
            last_error: Exception | None = None
            for attempt in range(3):
                try:
                    return original_request(session, method, url, **kwargs)
                except transient as exc:
                    last_error = exc
                    if attempt == 2:
                        raise
                    _time.sleep(0.6 * (attempt + 1))
            assert last_error is not None
            raise last_error

        bounded_request._firet_original = original_request
        requests.Session.request = bounded_request

    if task == "quotes_cn":
        return _first_frame(ak, [
            ("Tencent", ak.stock_zh_a_spot_tx),
        ])
    if task == "quotes_hk":
        return _first_frame(ak, [
            ("Sina", ak.stock_hk_spot),
        ])
    if task == "indices_cn":
        import pandas as pd

        frames = []
        for category in ("沪深重要指数", "上证系列指数"):
            try:
                frame = ak.stock_zh_index_spot_em(symbol=category)
                if frame is not None and not frame.empty:
                    frames.append(frame)
            except Exception:
                continue
        if frames:
            # 合并分类报价后按指数代码去重，保留分类行情优先返回的记录。
            combined = pd.concat(frames, ignore_index=True)
            if "代码" in combined.columns:
                combined["代码"] = combined["代码"].astype(str).str.replace(r"\.0$", "", regex=True).str.zfill(6)
                combined = combined.drop_duplicates(subset=["代码"], keep="first")
            return combined, "Eastmoney"
        raise ProviderFetchError("Eastmoney:empty")
    if task == "indices_hk":
        return _first_frame(ak, [("Sina", ak.stock_hk_index_spot_sina)])
    if task == "stock_bars":
        market = arguments["market"]
        code = arguments["code"]
        start = arguments["start_date"].replace("-", "")
        end = arguments["end_date"].replace("-", "")
        adjust = arguments.get("adjust", "")
        if market == "HKEX":
            return _first_frame(ak, [
                ("Eastmoney", lambda: ak.stock_hk_hist(
                    symbol=code, period="daily", start_date=start, end_date=end, adjust=adjust
                )),
            ], start=start, end=end)
        prefix = {"SSE": "sh", "SZSE": "sz", "BSE": "bj"}[market]
        return _first_frame(ak, [
            ("Tencent", lambda: ak.stock_zh_a_hist_tx(
                symbol=f"{prefix}{code}", start_date=start, end_date=end, adjust=adjust, timeout=20
            )),
        ], start=start, end=end)
    if task == "index_bars_cn":
        code = arguments["code"]
        start = arguments["start_date"].replace("-", "")
        end = arguments["end_date"].replace("-", "")
        from app.modules.instruments.codes import INDEX_SYMBOLS
        if code not in INDEX_SYMBOLS:
            raise ValueError("不支持的指数")
        prefix = "sz" if code.startswith("399") else "sh"
        return _first_frame(ak, [
            ("Tencent", lambda: ak.stock_zh_index_daily_tx(
                symbol=f"{prefix}{code}", start_date=start, end_date=end
            )),
        ], start=start, end=end)
    if task == "index_bars_hk":
        code = arguments["code"]
        start = arguments["start_date"].replace("-", "")
        end = arguments["end_date"].replace("-", "")
        return _first_frame(ak, [
            ("Eastmoney", lambda: ak.stock_hk_index_daily_em(symbol=code)),
        ], start=start, end=end)
    # 按品种固定分钟源，不能把仅含价格的时间线当成个股 OHLC。
    def minute_frame(sources):
        return _first_frame(ak, sources, target_date=arguments.get("target_date"))

    if task == "index_bars_minute_hk":
        from app.adapters.akshare.tencent_hk import recent_index_minutes, timeline_frame
        if not arguments.get("target_date"):
            return minute_frame([("TencentTimeline", lambda: recent_index_minutes(arguments["code"]))])
        return minute_frame([("TencentTimeline", lambda: timeline_frame(arguments["code"],index=True))])
    if task == "index_bars_minute_cn":
        from app.modules.instruments.codes import INDEX_SYMBOLS
        if arguments["code"] not in INDEX_SYMBOLS:
            raise ValueError("不支持的指数")
        prefix = "sz" if arguments["code"].startswith("399") else "sh"
        return minute_frame([
            ("Sina", lambda: ak.stock_zh_a_minute(symbol=f"{prefix}{arguments['code']}", period="1", adjust="")),
        ])
    if task == "stock_bars_minute":
        code = arguments["code"]
        market = arguments["market"]
        if market == "HKEX":
            return minute_frame([
                ("Eastmoney", lambda: ak.stock_hk_hist_min_em(symbol=code, period="1", adjust="")),
            ])
        prefix = {"SSE": "sh", "SZSE": "sz", "BSE": "bj"}[market]
        return minute_frame([
            ("Sina", lambda: ak.stock_zh_a_minute(symbol=f"{prefix}{code}", period="1", adjust="")),
        ])
    raise ValueError("unsupported_task")


def main() -> int:
    """读取一条受限请求并将 DataFrame 转为 JSON。"""
    try:
        request = json.load(sys.stdin)
        if not isinstance(request, dict):
            raise ValueError("invalid_request")
        task = request.get("task")
        arguments = request.get("arguments") or {}
        with contextlib.redirect_stdout(sys.stderr):
            frame, provider = _request_frame(task, arguments)
            records = json.loads(frame.to_json(orient="records", date_format="iso", force_ascii=False))
        if not isinstance(records, list):
            raise ValueError("invalid_rows")
        # 子进程协议固定使用 UTF-8 字节，避免 Windows 控制台编码破坏中文字段。
        sys.stdout.buffer.write(json.dumps({"ok": True, "provider": provider, "records": records}, ensure_ascii=False).encode("utf-8"))
        sys.stdout.flush()
        return 0
    except Exception as error:
        # 不回传上游响应正文、代理地址或本机环境，只报告可供回退的错误类型。
        response = {"ok": False, "error": type(error).__name__}
        if isinstance(error, ProviderFetchError):
            response["detail"] = str(error)
        sys.stdout.buffer.write(json.dumps(response, ensure_ascii=False).encode("utf-8"))
        sys.stdout.flush()
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
