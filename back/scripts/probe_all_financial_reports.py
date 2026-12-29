from app.integrations.akshare.business import fetch
for name in ("stock_lrb_em","stock_xjll_em"):
 try:
  rows=fetch(name,{"date":"20260930"},timeout=90)
  print(name,len(rows),"COLS",list(rows[0])[:52] if rows else [],flush=True)
  print("SAMPLE",rows[0] if rows else {},flush=True)
 except Exception as e:print(name,"ERROR",type(e).__name__,str(e)[:250],flush=True)
