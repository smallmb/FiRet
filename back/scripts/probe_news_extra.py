import httpx
from concurrent.futures import ThreadPoolExecutor
routes=["/cls/telegraph/hk","/wallstreetcn/live/hk-stock","/wallstreetcn/live/a-stock","/gelonghui/home/stock","/zhitongcaijing/ajj","/stcn/gs","/cls/telegraph/announcement"]
def check(route):
 try:
  r=httpx.get("http://127.0.0.1:1200"+route,timeout=17,follow_redirects=False)
  return route,r.status_code,r.headers.get("content-type",""),r.text[:40]
 except Exception as e:return route,type(e).__name__,str(e)[:70]
with ThreadPoolExecutor(max_workers=4) as pool:
 for x in pool.map(check,routes):print(x,flush=True)
