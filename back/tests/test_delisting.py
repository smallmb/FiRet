"""退市股票适配器解析与退市同步逻辑单元测试。"""

from datetime import date

import pandas as pd

from app.adapters.akshare.delisted import _extract_rows, _normalize_code, _parse_date


def test_normalize_code_and_parse_date():
    assert _normalize_code("2717") == "002717"
    assert _normalize_code("688121.SH") == "688121"
    assert _normalize_code(" 002731 ") == "002731"
    assert _normalize_code("") is None
    assert _normalize_code("1234567") is None

    assert _parse_date(date(2026, 12, 14)) == date(2026, 12, 14)
    assert _parse_date("2026-11-13") == date(2026, 11, 13)
    assert _parse_date("20261204") == date(2026, 12, 4)
    assert _parse_date("-") is None
    assert _parse_date(None) is None


def test_extract_rows_normalizes_sse_and_szse():
    sh_df = pd.DataFrame([
        {"公司代码": "688121", "公司简称": "*ST卓然", "暂停上市日期": date(2026, 12, 4)},
        {"公司代码": "688496", "公司简称": "*ST清越", "暂停上市日期": "2026-12-11"},
    ])
    sh_records = _extract_rows(sh_df, "SSE", "akshare:stock_info_sh_delist")
    assert [(r.symbol, r.name, r.delisted_at) for r in sh_records] == [
        ("SSE:688121", "*ST卓然", date(2026, 12, 4)),
        ("SSE:688496", "*ST清越", date(2026, 12, 11)),
    ]

    sz_df = pd.DataFrame([
        {"证券代码": "002717", "证券简称": "*ST岭南", "终止上市日期": "2026-12-14"},
        {"证券代码": "2731", "证券简称": "萃华退", "终止上市日期": date(2026, 11, 13)},
    ])
    sz_records = _extract_rows(sz_df, "SZSE", "akshare:stock_info_sz_delist")
    assert [(r.symbol, r.name, r.delisted_at) for r in sz_records] == [
        ("SZSE:002717", "*ST岭南", date(2026, 12, 14)),
        ("SZSE:002731", "萃华退", date(2026, 11, 13)),
    ]
