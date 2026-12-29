from app.integrations.akshare.business import fetch
for symbol in ("02800","07552","01810","03033"):
 try:
  r=fetch("stock_hk_security_profile_em",{"symbol":symbol},timeout=25)
  print(symbol,{k:r[0].get(k) for k in ("证券简称","证券类型","板块","上市日期")} if r else None,flush=True)
 except Exception as e:print(symbol,"ERR",str(e)[:150],flush=True)
