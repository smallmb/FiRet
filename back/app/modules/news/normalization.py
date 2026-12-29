"""News identity, timestamp and content normalization."""
import hashlib,html,re
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import urlsplit,urlunsplit,parse_qsl,urlencode
import xml.etree.ElementTree as ET

BAD_QUERY_KEYS={"utm_source","utm_medium","utm_campaign","utm_content","utm_term","from","spm"}

class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts=[]
        self.hidden=0
    def handle_starttag(self,tag,attrs):
        if tag in ("script","style"):self.hidden+=1
    def handle_endtag(self,tag):
        if tag in ("script","style"):self.hidden=max(0,self.hidden-1)
    def handle_data(self,data):
        if not self.hidden:self.parts.append(data)

def clear_markup(value,maxlen=2500):
    parser=TextExtractor()
    try:parser.feed(value or "")
    except Exception:return ""
    return re.sub(r"\s+"," "," ".join(parser.parts)).strip()[:maxlen]

def normalize_url(raw):
    try:
        s=urlsplit(html.unescape((raw or "").strip()))
        if s.scheme not in ("http","https") or not s.netloc or s.username or s.password:return None
        query=urlencode([(k,v) for k,v in parse_qsl(s.query,keep_blank_values=True) if k.lower() not in BAD_QUERY_KEYS])
        return urlunsplit((s.scheme.lower(),s.netloc.lower(),s.path,query,""))
    except Exception:return None

def parse_time(value):
    if not value:return None
    try:
        result=parsedate_to_datetime(value)
    except Exception:
        try:result=datetime.fromisoformat(value.replace("Z","+00:00"))
        except ValueError:return None
    if result.tzinfo is None: result=result.replace(tzinfo=timezone.utc)
    return result.astimezone(timezone.utc)

def parse_feed(raw,max_items=100):
    if len(raw)>4*1024*1024:raise ValueError("feed too large")
    root=ET.fromstring(raw)
    rss=root.findall(".//item")
    if not rss and root.tag.endswith("feed"):
        raise ValueError("Atom feed not supported by this parser; source must expose RSS")
    items=[]
    for item in rss[:max_items]:
        title=clear_markup(item.findtext("title"),500)
        link=normalize_url(item.findtext("link"))
        if not title or not link:continue
        desc=item.findtext("description") or item.findtext("{http://purl.org/rss/1.0/modules/content/}encoded") or ""
        pub=item.findtext("pubDate") or item.findtext("{http://purl.org/dc/elements/1.1/}date")
        summary=clear_markup(desc,2500)
        guid=item.findtext("guid")
        items.append({
            "title":title,"canonical_url":link,"external_id":(guid or "")[:160] or None,
            "summary":summary or None,"published_at":parse_time(pub),
            "dedupe_key":hashlib.sha256(link.encode("utf-8")).hexdigest(),
            "content_hash":hashlib.sha256((title+"\n"+summary).encode("utf-8")).hexdigest(),
            "language":"zh-CN",
        })
    return items

def normalize_direct(rows, max_items=100):
    """Only persist articles with a genuine source URL and publication time."""
    articles = []
    seen = set()
    for row in rows[:max_items]:
        link = normalize_url(row.get("链接"))
        summary = clear_markup(row.get("摘要") or row.get("内容"), 2500)
        title = clear_markup(row.get("标题"), 500) or summary[:120]
        try:
            moment = datetime.fromisoformat(str(row.get("发布时间")))
            if moment.tzinfo is None:
                moment = moment.replace(tzinfo=ZoneInfo("Asia/Shanghai"))
        except (TypeError, ValueError):
            continue
        if not title or not link or link in seen:
            continue
        seen.add(link)
        articles.append({
            "title": title, "canonical_url": link, "external_id": (str(row.get("external_id") or "")[:160] or None),
            "summary": summary or None, "published_at": moment.astimezone(timezone.utc),
            "dedupe_key": hashlib.sha256(link.encode("utf-8")).hexdigest(),
            "content_hash": hashlib.sha256((title+"\\n"+summary).encode("utf-8")).hexdigest(),
            "language": "zh-CN",
        })
    return articles
