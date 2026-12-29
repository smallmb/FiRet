"""Read-only cross-check BSE/HK stock source inputs before production enabling."""
import inspect
from concurrent.futures import ThreadPoolExecutor
import subprocess,sys,json,os
import akshare as ak
calls=[
 ("bse_value","stock_value_em",{"symbol":"920000"}),
 ("bse_holders","stock_gdfx_top_10_em",{"symbol":"bj920000","date":"20260930"}),
 ("bse_balance","stock_balance_sheet_by_report_em",{"symbol":"BJ920000"}),
 ("hk_security","stock_hk_security_profile_em",{"symbol":"00700"}),
 ("hk_comparison","stock_hk_valuation_comparison_em",{"symbol":"00700"}),
 ("hk_dividend","stock_hk_dividend_payout_em",{"symbol":"00700"}),
 ("bse_bsheet_all","stock_zcfz_bj_em",{"date":"20260930"}),
]
def task(e):
 tag,fn,kw=e
 code="import json,akshare as ak,sys; d=getattr(ak,sys.argv[1])(**json.loads(sys.argv[2])); print(json.dumps({'columns':list(d.columns),'length':len(d),'sample':d.head(2).to_dict(orient='records')},default=str,ensure_ascii=False))"
 try:
  p=subprocess.run([sys.executable,"-c",code,fn,json.dumps(kw)],text=True,capture_output=True,encoding="utf-8",errors="replace",timeout=40,env={**os.environ,"OPENBLAS_NUM_THREADS":"1","OMP_NUM_THREADS":"1"})
  return tag,p.returncode,p.stdout[:2000],p.stderr[-220:]
 except Exception as e:return tag,"ERROR",str(e)[:210],""
with ThreadPoolExecutor(max_workers=3) as pool:
 for result in pool.map(task,calls):print("PROBE",result,flush=True)
for name in ("stock_hk_valuation_baidu","stock_hk_security_profile_em","stock_bj_a_spot_em"):
 f=getattr(ak,name,None)
 if not f:continue
 print("SIG",name,inspect.signature(f),flush=True)
 if name=="stock_hk_valuation_baidu":
  src=inspect.getsource(f)
  print("SOURCE",src[:5500],flush=True)
