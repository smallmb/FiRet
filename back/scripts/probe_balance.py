import akshare as ak
import inspect
from concurrent.futures import ThreadPoolExecutor
def run(kind):
 try:
  if kind=="a":
   api=ak.stock_balance_sheet_by_report_em
   print("A_SIG",str(inspect.signature(api)),flush=True)
   frame=api(symbol="SH600036")
   print("A_DIMS",len(frame),list(frame.columns)[:90],flush=True)
   for k in frame.columns:
    if any(term in k for term in ("报告期","资产总计","负债合计","资产合计","负债总计","资产总额","负债总额")):
     print("A_COL",k,frame[k].head(3).to_list(),flush=True)
  else:
   df=ak.stock_financial_hk_report_em(stock="00700",symbol="资产负债表",indicator="年度")
   found=df[df["STD_ITEM_NAME"].astype(str).str.contains("资产总计|资产总额|总资产|负债合计|负债总额|总负债",regex=True)]
   print("HK_FOUND",found[["REPORT_DATE","STD_ITEM_NAME","AMOUNT"]].head(15).to_json(orient="records",force_ascii=False),flush=True)
 except Exception as e:print(kind,"ERR",repr(e)[:300],flush=True)
with ThreadPoolExecutor(max_workers=2) as pool:list(pool.map(run,["a","hk"]))
