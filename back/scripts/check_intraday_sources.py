"""核验本机 AKShare 分时接口，输出字段与时间覆盖，不输出环境配置。"""

from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import sys

import akshare as ak
import requests


def main() -> None:
    """给核验请求设置网络超时，分别检查指数、A 股及港股分时。"""
    sys.stdout.reconfigure(encoding="utf-8")
    original_request = requests.Session.request

    def bounded_request(session, method, url, **kwargs):
        kwargs.setdefault("timeout", 10)
        return original_request(session, method, url, **kwargs)

    requests.Session.request = bounded_request
    cases = {
        "index_cn_sina": lambda: ak.stock_zh_a_minute(symbol="sh000001", period="1"),
        "stock_cn_sina": lambda: ak.stock_zh_a_minute(symbol="sh600036", period="1"),
        "stock_hk_eastmoney": lambda: ak.stock_hk_hist_min_em(symbol="00700", period="1"),
    }
    print(json.dumps({"akshare_version": ak.__version__}), flush=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = {pool.submit(fetch): name for name, fetch in cases.items()}
        for future in as_completed(futures):
            name = futures[future]
            try:
                frame = future.result()
                print(json.dumps({"case": name, "rows": len(frame), "columns": list(frame.columns), "first": frame.iloc[0].to_dict() if len(frame) else None, "last": frame.iloc[-1].to_dict() if len(frame) else None}, ensure_ascii=False, default=str), flush=True)
            except Exception as error:
                print(json.dumps({"case": name, "error": type(error).__name__}), flush=True)


if __name__ == "__main__":
    main()
