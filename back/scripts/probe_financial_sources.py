"""Bounded AKShare shape probe with separate child processes; no DB writes."""
import concurrent.futures, subprocess, sys
jobs=[
 ("a_abstract","stock_financial_abstract",{"symbol":"600036"}),
 ("a_ths","stock_financial_abstract_ths",{"symbol":"600036","indicator":"按报告期"}),
 ("a_value","stock_value_em",{"symbol":"600036"}),
 ("a_profile","stock_individual_info_em",{"symbol":"600036"}),
 ("hk_finance","stock_financial_hk_analysis_indicator_em",{"symbol":"00700","indicator":"年度"}),
 ("hk_profile","stock_hk_company_profile_em",{"symbol":"00700"}),
 ("hk_value","stock_hk_valuation_baidu",{"symbol":"00700","indicator":"总市值","period":"近一年"}),
]
child=r"""
import akshare as ak,json,inspect,sys
fn=getattr(ak,sys.argv[1]);kw=json.loads(sys.argv[2])
print('signature',inspect.signature(fn),flush=True)
try:
 df=fn(**kw)
 print('size',len(df),'columns',list(df.columns),'sample',df.head(2).to_json(orient='records',force_ascii=False,date_format='iso')[:1100],flush=True)
except Exception as e: print('ERROR',repr(e)[:450],flush=True)
"""
import json
def probe(item):
 name,api,kw=item
 try:
  p=subprocess.run([sys.executable,'-c',child,api,json.dumps(kw)],text=True,capture_output=True,timeout=22,encoding='utf-8',errors='replace')
  return name,p.stdout[:1700],p.stderr[-250:]
 except Exception as e: return name,repr(e),''
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
 for result in pool.map(probe,jobs):print('AK',result,flush=True)
