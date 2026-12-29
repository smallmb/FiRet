"""Probe upstream sources; no writes."""
import concurrent.futures as f
import httpx, akshare as ak
routes=['/cls/telegraph','/wallstreetcn/live','/gelonghui/live','/zhitongcaijing','/zhitongcaijing/aqs','/reuters/markets','/panewslab/news']
def probe_route(route):
 try:
  r=httpx.get('http://127.0.0.1:1200'+route,timeout=18,follow_redirects=True)
  return (route,r.status_code,r.headers.get('content-type'),r.text[:110].replace('\n',' '))
 except Exception as e: return (route,type(e).__name__,str(e)[:120])
with f.ThreadPoolExecutor(max_workers=4) as pool:
 for result in pool.map(probe_route,routes): print('RSS',result,flush=True)
