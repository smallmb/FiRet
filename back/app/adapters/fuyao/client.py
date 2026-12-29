"""Allowlisted official REST endpoints; no caller-supplied host or redirect."""
import json,re
import httpx
from .credentials import validate_key
BASE="https://fuyao.aicubes.cn"
ENDPOINTS={
 "test":"/api/meta/tickers/search",
 "history":"/api/a-share/prices/historical-batch",
 "income":"/api/a-share/financials/income-statements-batch",
 "balance":"/api/a-share/financials/balance-sheets-batch",
 "cashflow":"/api/a-share/financials/cash-flow-statements-batch",
 "valuation":"/api/a-share/valuations/snapshot",
 "industry":"/api/a-share-index/constituents/ths-index-list-by-stock",
 "news":"/api/news/stock/timeline-list",
 "flash":"/api/news/flash/list",
 "flash_refresh":"/api/news/flash/refresh",
 "adjustment":"/api/a-share/corporate-actions/adjustment-factors",
}
class ProviderError(Exception):
    def __init__(self,code):self.code=code;super().__init__(f"Fuyao code {code}")

def thscode(symbol):
    m=re.fullmatch(r"(SSE|SZSE|BSE):([0-9]{6})",symbol)
    if not m:raise ValueError("unsupported security")
    return m[2]+"."+{"SSE":"SH","SZSE":"SZ","BSE":"BJ"}[m[1]]

def get(key,kind,params,*,transport=None):
    validate_key(key)
    path=ENDPOINTS[kind]
    try:
        with httpx.Client(timeout=httpx.Timeout(20,connect=8),follow_redirects=False,trust_env=False,transport=transport) as c:
            with c.stream("GET",BASE+path,params=params,headers={"X-api-key":key,"Accept":"application/json"}) as r:
                if r.status_code!=200:raise ProviderError(r.status_code)
                buf=bytearray()
                for chunk in r.iter_bytes():
                    buf.extend(chunk)
                    if len(buf)>16*1024*1024:raise ProviderError("oversize")
                body=json.loads(buf)
    except ProviderError:raise
    except (httpx.HTTPError,ValueError,UnicodeError):raise ProviderError("network_or_response") from None
    if not isinstance(body,dict):raise ProviderError("invalid_envelope")
    if body.get("code")!=0:
        code=body.get("code")
        raise ProviderError(code if type(code) is int else "invalid_envelope")
    if not isinstance(body.get("data"),dict):raise ProviderError("invalid_data")
    return body["data"]
