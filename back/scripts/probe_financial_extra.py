import akshare as ak
from concurrent.futures import ThreadPoolExecutor
def run(job):
 name,fn,kw=job
 try:
  df=getattr(ak,fn)(**kw)
  return name,len(df),list(df.columns)[:20],df.head(2).to_json(orient='records',force_ascii=False)[:350]
 except Exception as e:return name,repr(e)[:200]
jobs=[
 ('a_labels','stock_financial_abstract',{'symbol':'600036'}),
 ('a_shareholders','stock_gdfx_top_10_em',{'symbol':'sh600036','date':'20260930'}),
 ('a_company','stock_profile_cninfo',{'symbol':'600036'}),
 ('hk_report','stock_financial_hk_report_em',{'stock':'00700','symbol':'资产负债表','indicator':'年度'}),
]
with ThreadPoolExecutor(max_workers=4) as p:
 for r in p.map(run,jobs):
  if r[0]=='a_labels' and len(r)>3:
   df=ak.stock_financial_abstract(symbol='600036')
   print('LABELS',list(zip(df['选项'].to_list(),df['指标'].to_list()))[:80],flush=True)
  else: print('RESULT',r,flush=True)
