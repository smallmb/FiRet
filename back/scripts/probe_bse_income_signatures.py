import akshare as a,inspect
for n in ("stock_yjbb_em","stock_lrb_em","stock_xjll_em"):
 f=getattr(a,n,None)
 print("SIG",n,inspect.signature(f) if f else None,flush=True)
 if f:
  print("DOC",(inspect.getdoc(f) or "")[:300],flush=True)
