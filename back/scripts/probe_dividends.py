import akshare as ak,json
from concurrent.futures import ThreadPoolExecutor
def item(spec):
 name,func,kw=spec
 try:
  x=getattr(ak,func)(**kw)
  return name,len(x),list(x.columns),x.head(3).to_json(orient="records",force_ascii=False,date_format="iso")[:2000]
 except Exception as e:return name,"error",repr(e)[:240]
with ThreadPoolExecutor(max_workers=2) as pool:
 for r in pool.map(item,[("a_div","stock_fhps_detail_em",{"symbol":"600036"}),("bse_div","stock_fhps_detail_em",{"symbol":"920000"}),("hk_soc","stock_hsgt_hold_stock_em",{"market":"港股通","indicator":"5日排行"})]):
  print("PROBE",r,flush=True)
