"""AKShare business adapter, bounded subprocess isolates unreliable source calls."""
from __future__ import annotations
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any

from app.platform.source_gate import SourceGate
from app.adapters.akshare.client import run_bounded

_GATE = SourceGate(interval=1.0, threshold=4, cooldown=120)

ALLOWED = {
    "stock_financial_abstract",
    "stock_balance_sheet_by_report_em",
    "stock_value_em",
    "stock_profile_cninfo",
    "stock_gdfx_top_10_em",
    "stock_financial_hk_analysis_indicator_em",
    "stock_hk_company_profile_em",
    "stock_financial_hk_report_em",
    "stock_hk_valuation_baidu",
    "stock_hk_security_profile_em",
    "stock_hk_dividend_payout_em",
    "stock_fhps_detail_em",
    "stock_zcfz_bj_em",
    "stock_lrb_em",
    "stock_xjll_em",
    "stock_info_global_em",
    "stock_info_global_futu",
    "stock_info_global_ths",
    "stock_notice_report",
    "stock_news_em",
    "stock_industry_category_cninfo",
    "index_stock_cons_csindex",
    "index_stock_cons",
    "index_stock_cons_sina",
    "macro_china_gdp",
    "macro_china_cpi",
    "macro_china_ppi",
    "macro_china_urban_unemployment",
    "macro_china_national_tax_receipts",
    "macro_china_czsr",
    "macro_china_lpr",
    "macro_china_nbs_nation",

}

CHILD = r"""
import contextlib,json,sys,akshare as ak
api = sys.argv[1]
kw = json.load(sys.stdin)
try:
    with contextlib.redirect_stdout(sys.stderr):
        df=getattr(ak,api)(**kw)
    if api == "macro_china_nbs_nation":
        df = df.rename_axis("index").reset_index()
    print(df.to_json(orient="records",force_ascii=False,date_format="iso"),flush=True)
except Exception as exc:
    print(json.dumps({"error":str(exc)[:250],"error_type":type(exc).__name__},ensure_ascii=False),flush=True)
"""

def fetch(api: str, arguments: dict[str, Any], timeout: int = 50) -> list[dict[str, Any]]:
    if api not in ALLOWED:
        raise ValueError(f"not approved AKShare interface: {api}")
    if not 1 <= timeout <= 300:
        raise ValueError("invalid business source timeout")
    _GATE.before(api)
    try:
        output, returncode = asyncio.run(run_bounded(
            [sys.executable, "-c", CHILD, api],
            json.dumps(arguments, ensure_ascii=False).encode("utf-8"),
            timeout=timeout,
            env={**os.environ, "PYTHONIOENCODING": "utf-8", "OPENBLAS_NUM_THREADS": "1",
                 "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1"},
        ))
        if returncode != 0:
            raise RuntimeError(f"{api}: process failure")
        try:
            payload = json.loads(output.decode("utf-8"))
        except (UnicodeError, ValueError) as exc:
            raise RuntimeError(f"{api}: invalid JSON") from exc
        if isinstance(payload, dict):
            raise RuntimeError(f"{api}: {payload.get('error_type', 'Error')}: {str(payload.get('error', ''))[:250]}")
        if not isinstance(payload, list) or any(not isinstance(row, dict) for row in payload):
            raise RuntimeError(f"{api}: expected list of records")
    except TimeoutError as exc:
        _GATE.failure(api)
        raise RuntimeError(f"{api}: timeout") from exc
    except Exception:
        _GATE.failure(api)
        raise
    else:
        _GATE.success(api)
        return payload
