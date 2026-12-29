"""Loopback RSSHub HTTP transport with bounded reads."""
import httpx
from urllib.parse import urlsplit

def local_feed_url(base_url, path):
    base = urlsplit(base_url.rstrip("/"))
    if (base.scheme != "http" or base.hostname not in {"127.0.0.1", "localhost"}
            or base.username or base.password or not base.port or base.path
            or base.query or base.fragment):
        raise ValueError("only local RSSHub base URL is permitted")
    return base_url.rstrip("/") + path

def fetch_feed(url, max_bytes=4 * 1024 * 1024):
    with httpx.stream("GET", url, timeout=28, follow_redirects=False,
                      headers={"Accept":"application/rss+xml,application/xml,text/xml"},
                      trust_env=False) as response:
        response.raise_for_status()
        if "xml" not in response.headers.get("content-type", "").lower():
            raise ValueError("RSSHub did not return XML")
        data = bytearray()
        for chunk in response.iter_bytes(chunk_size=65536):
            if len(data) + len(chunk) > max_bytes:
                raise ValueError("feed too large")
            data.extend(chunk)
        return bytes(data)
