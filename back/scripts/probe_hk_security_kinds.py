import akshare as a
for code in ("02800","03033","07552","00700","01810"):
 try:
  d=a.stock_hk_security_profile_em(symbol=code)
  print("SECURITY",code,d[[x for x in ["证券简称","证券类型","板块"] if x in d.columns]].to_json(orient="records",force_ascii=False),flush=True)
 except Exception as e:print("SECURITY",code,type(e).__name__,str(e)[:180],flush=True)
