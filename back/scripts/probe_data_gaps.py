"""Test data shape and magnitude, read-only. Strict bounds per process."""
import concurrent.futures, json, subprocess, sys, inspect
jobs=[
 ("hk_cap", "stock_hk_valuation_baidu", {"symbol":"00700","indicator":"总市值","period":"近一年"}),
 ("hk_pe", "stock_hk_valuation_baidu", {"symbol":"00700","indicator":"市盈率(TTM)","period":"近一年"}),
 ("hk_pb", "stock_hk_valuation_baidu", {"symbol":"00700","indicator":"市净率","period":"近一年"}),
 ("hk_compare", "stock_hk_valuation_comparison_em", {"symbol":"00700"}),
 ("hk_securities", "stock_hk_security_profile_em", {"symbol":"00700"}),
 ("bse_fin", "stock_financial_abstract", {"symbol":"920000"}),
 ("bse_profile", "stock_profile_cninfo", {"symbol":"920000"}),
 ("bse_value", "stock_value_em", {"symbol":"920000"}),
 ("hk_holding_alt", "stock_hk_dividend_payout_em", {"symbol":"00700"}),
 ("hk_fin_quarter", "stock_financial_hk_analysis_indicator_em", {"symbol":"00700","indicator":"报告期"}),
]
child=r"""
import json,inspect,sys,akshare as a
name,kwargs=sys.argv[1:3]
fn=getattr(a,name)
print('SIGNATURE',str(inspect.signature(fn)),flush=True)
try:
 df=fn(**json.loads(kwargs))
 print('ROWS',len(df),'COLS',list(df.columns)[:45],flush=True)
 print('FIRST',df.head(2).to_json(orient='records',force_ascii=False,date_format='iso')[:1300],flush=True)
 print('LAST',df.tail(2).to_json(orient='records',force_ascii=False,date_format='iso')[:900],flush=True)
except Exception as e:print('ERROR',type(e).__name__,str(e)[:550],flush=True)
"""
def work(job):
 key,func,params=job
 try:
  p=subprocess.run([sys.executable,'-c',child,func,json.dumps(params)],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=30)
  return key,p.stdout[:2200],p.stderr[-200:]
 except Exception as e:return key,str(e),''
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
 for res in ex.map(work,jobs): print('PROBE',json.dumps(res,ensure_ascii=False),flush=True)
