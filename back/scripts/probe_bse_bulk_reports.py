"""Bounded shape probe for one-shot BSE income/cashflow source."""
import subprocess,sys,os,json
probe=r"""
import akshare as ak,json,sys
name=sys.argv[1]
df=getattr(ak,name)(date='20260930')
cols=list(df.columns)
bse=df[df['股票代码'].astype(str).str.match(r'^(920|83|87|88)')] if '股票代码' in df else df.head(0)
print(json.dumps({'API':name,'shape':list(df.shape),'columns':cols[:90],'BSE_COUNT':len(bse),
'sample':bse.head(2).to_dict(orient='records')},ensure_ascii=False,default=str)[:6500])
"""
for name in ("stock_lrb_em","stock_xjll_em"):
 try:
  r=subprocess.run([sys.executable,"-c",probe,name],capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=55,env={**os.environ,"OPENBLAS_NUM_THREADS":"1","OMP_NUM_THREADS":"1"})
  print(name,"EXIT",r.returncode,"OUT",r.stdout[:7500],"ERR",r.stderr[-220:],flush=True)
 except Exception as exc:print(name,type(exc).__name__,str(exc)[:200],flush=True)
