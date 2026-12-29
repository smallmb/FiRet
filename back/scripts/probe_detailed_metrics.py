from app.integrations.akshare.business import fetch
for api,params in [('stock_financial_abstract',{'symbol':'600036'}),('stock_financial_hk_analysis_indicator_em',{'symbol':'00700','indicator':'年度'})]:
 try:
  rows=fetch(api,params,timeout=65)
  print('API',api,'ROWS',len(rows),flush=True)
  if api=='stock_financial_abstract':
   for x in rows: print(str(x.get('选项'))+'|'+str(x.get('指标'))+' = '+str(x.get('20260930',x.get('20251231'))),flush=True)
  else:
   for k,v in rows[0].items():
    if k not in ('SECUCODE','SECURITY_CODE','SECURITY_NAME_ABBR','ORG_CODE'):print(k,'=',v,flush=True)
 except Exception as e:print('ERROR',type(e).__name__,str(e)[:250],flush=True)
