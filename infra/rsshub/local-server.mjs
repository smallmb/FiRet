// Local RSSHub API adapter. Only approved FiReT feed paths; not a public RSS relay.
import {createServer} from 'node:http';
import {pathToFileURL} from 'node:url';
import path from 'node:path';
const runtime=process.env.FIRET_RSSHUB_RUNTIME;
if(!runtime)throw Error('FIRET_RSSHUB_RUNTIME not set');
// Verified export target from the pinned RSSHub package's package.json.
const entry=path.join(runtime,'node_modules','rsshub','dist-lib','pkg.mjs');
const RSSHub=await import(pathToFileURL(entry).href);
const init=RSSHub.init??RSSHub.default?.init;
const request=RSSHub.request??RSSHub.default?.request;
if(typeof init!=='function'||typeof request!=='function')throw Error('Unsupported RSSHub library API');
await init({CACHE_TYPE:'memory',CACHE_EXPIRE:60,LISTEN_INADDR_ANY:0, ...(process.env.PROXY_URI?{PROXY_URI:process.env.PROXY_URI}:{})});
const routes=new Set(['/cls/telegraph','/cls/telegraph/hk','/cls/telegraph/announcement','/wallstreetcn/live','/wallstreetcn/live/a-stock','/wallstreetcn/live/hk-stock','/gelonghui/live','/gelonghui/home/stock']);
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&apos;'}[c]));
function safeUrl(v){try{const u=new URL(v);return ['http:','https:'].includes(u.protocol)&&!u.username&&!u.password?u.href:null}catch{return null}}
function asRss(data){
 // RSSHub's documented request() yields parsed route data. Accommodate RSS parser's
 // items and native route's item arrays; fail closed if the contract changes.
 const feed=data?.rss?.channel??data?.channel??data;
 const items=feed?.items??feed?.item;
 if(!Array.isArray(items))throw Error('Unsupported RSSHub response shape');
 const out=[];
 for(const it of items.slice(0,300)){
  const link=safeUrl(it.link);if(!it.title||!link)continue;
  const raw=it.pubDate??it.isoDate??it.published??it.date;
  const pub=raw?new Date(raw):null;
  const description=it.description??it.content??it.contentSnippet??it.summary??'';
  out.push('<item><title>'+esc(it.title)+'</title><link>'+esc(link)+'</link><guid isPermaLink="false">'+esc(it.guid??it.id??link)+'</guid><description>'+esc(description)+'</description>'+(pub&&Number.isFinite(pub.valueOf())?'<pubDate>'+pub.toUTCString()+'</pubDate>':'')+'</item>');
 }
 if(!out.length)throw Error('No valid feed items');
 return '<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>'+esc(feed.title??'RSSHub')+'</title><link>'+esc(safeUrl(feed.link)??'http://127.0.0.1:1200/')+'</link><description>'+esc(feed.description??'')+'</description>'+out.join('')+'</channel></rss>';
}
const running=new Map();
let active=0;
const server=createServer(async(req,res)=>{
 if(req.method!=='GET'){res.writeHead(405).end();return}
 if(req.url==='/health'){res.writeHead(200,{'Content-Type':'application/json'}).end(JSON.stringify({status:'ok',service:'firet-rsshub-native'}));return}
 if(!routes.has(req.url)){res.writeHead(404).end();return}
 try{
  let job=running.get(req.url);
  if(!job){
   if(active>=3){res.writeHead(503,{'Retry-After':'15'}).end();return}
   active++;
   job=Promise.resolve().then(()=>request(req.url)).then(asRss).finally(()=>{active--;running.delete(req.url)});
   running.set(req.url,job);
  }
  let timer;
  try{
   const xml=await Promise.race([job,new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('feed timeout')),24000)})]);
   if(Buffer.byteLength(xml)>4*1024*1024)throw Error('feed too large');
   res.writeHead(200,{'Content-Type':'application/rss+xml; charset=utf-8','Cache-Control':'no-store'}).end(xml);
  }finally{clearTimeout(timer)}
 }catch(e){console.warn('feed failed',req.url,e?.name??'Error',String(e?.message??'').slice(0,160));res.writeHead(502).end('RSSHub upstream unavailable')}
});
const port=Number(process.env.PORT??1200);
server.listen(port,'127.0.0.1',()=>console.log('FiReT native RSSHub listening',port));
