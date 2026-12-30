"""SearXNG 搜索与公开网页正文适配。"""
from __future__ import annotations

import ipaddress
import json
import socket
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import httpx
from bs4 import BeautifulSoup
from pydantic import BaseModel, Field, field_validator
from trafilatura import extract

SETTINGS = Path(__file__).resolve().parents[2] / "var" / "web-search.json"


class SearchError(Exception):
    """向调用方提供可读的搜索错误。"""


class SearchConfig(BaseModel):
    base_url: str = Field(default="", max_length=2048)

    @field_validator("base_url")
    @classmethod
    def validate_url(cls, value):
        value = value.strip().rstrip("/")
        if not value:
            return ""
        url = urlsplit(value)
        _ = url.port
        if url.scheme not in ("http", "https") or not url.hostname or url.username or url.password or url.query or url.fragment:
            raise ValueError("请填写不含账号、查询参数的 SearXNG 服务地址。")
        host = url.hostname.rstrip(".")
        if host.lower() == "metadata.google.internal":
            raise ValueError("不允许使用云元数据或链路本地地址作为搜索服务地址。")
        try:
            ip = ipaddress.ip_address(host.split("%", 1)[0])
        except ValueError:
            ip = None
        if ip is not None:
            target = getattr(ip, "ipv4_mapped", None) or ip
            if target.is_link_local or target.is_multicast or target.is_unspecified:
                raise ValueError("不允许使用云元数据或链路本地地址作为搜索服务地址。")
        return value


def load_config():
    """读取用户设置，未配置时不发起联网请求。"""
    return SearchConfig.model_validate_json(SETTINGS.read_bytes()) if SETTINGS.exists() else SearchConfig()


def save_config(config):
    """原子保存本机搜索服务地址。"""
    SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    temporary = SETTINGS.with_suffix(".tmp")
    temporary.write_text(config.model_dump_json(), encoding="utf-8")
    temporary.replace(SETTINGS)


def _search_json(config, params):
    """请求搜索服务，本机服务直连以免被系统代理转发。"""
    host = urlsplit(config.base_url).hostname
    local = host in ("localhost", "127.0.0.1", "::1", "searxng")
    response = httpx.get(config.base_url + "/search", params=params, timeout=15,
                         follow_redirects=False, trust_env=not local)
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, dict) or not isinstance(data.get("results"), list):
        raise ValueError("搜索响应缺少结果列表")
    return data


def web_search(query, topic="general", config=None):
    """调用 SearXNG JSON 搜索，保留来源与抓取时间。"""
    config = config or load_config()
    if not config.base_url:
        raise SearchError("请先在设置中配置 SearXNG 搜索服务。")
    params = {"q": query[:300], "format": "json", "language": "zh-CN", "categories": topic}
    scope = topic
    primary_failed = False
    try:
        try:
            data = _search_json(config, params)
        except httpx.HTTPStatusError as exc:
            # 新闻搜索上游可能暂时返回网关错误，允许改用网页搜索。
            if topic != "news" or exc.response.status_code not in (502, 503, 504):
                raise
            data = {"results": []}
            primary_failed = True
        except httpx.TimeoutException:
            if topic != "news":
                raise
            data = {"results": []}
            primary_failed = True
        if topic == "news" and not data["results"]:
            primary_failed = primary_failed or bool(data.get("unresponsive_engines"))
            # 部分新闻引擎在本机网络下会拒绝访问，使用可独立指定的网页引擎补查。
            fallback = {"q": query[:300], "format": "json", "language": "zh-CN",
                        "engines": "360search,yandex,bing"}
            data = _search_json(config, fallback)
            scope = "web_fallback"
            if not data["results"] and (primary_failed or data.get("unresponsive_engines")):
                raise SearchError("新闻及网页搜索引擎暂不可用，请检查 SearXNG 的网络和引擎状态。")
        elif not data["results"] and data.get("unresponsive_engines"):
            raise SearchError("搜索引擎暂不可用，请检查 SearXNG 的网络和引擎状态。")
    except httpx.TimeoutException:
        raise SearchError("搜索服务响应超时，请稍后重试或缩短关键词。") from None
    except httpx.HTTPStatusError as exc:
        raise SearchError(f"搜索服务返回 HTTP {exc.response.status_code}，请检查服务和搜索引擎状态。") from None
    except httpx.RequestError:
        raise SearchError("无法连接搜索服务，请检查 SearXNG 地址和运行状态。") from None
    except (ValueError, AttributeError):
        raise SearchError("搜索服务未返回有效 JSON，请检查 SearXNG 的 JSON 输出设置。") from None
    now = datetime.now(timezone.utc).isoformat()
    results = []
    for item in data["results"][:8]:
        if not isinstance(item, dict):
            continue
        url = item.get("url", "")
        if not isinstance(url, str) or urlsplit(url).scheme not in ("http", "https"):
            continue
        snippet = BeautifulSoup(str(item.get("content") or ""), "html.parser").get_text(" ", strip=True)
        results.append(dict(title=str(item.get("title") or "")[:250], url=url,
                            snippet=snippet[:700], published_at=item.get("publishedDate"),
                            engine=item.get("engine"), fetched_at=now))
    return dict(query=query, results=results, fetched_at=now, search_scope=scope)


def _public_target(url):
    """解析公开地址并固定连接 IP，避免网页地址访问本机服务。"""
    parsed = urlsplit(url)
    if (parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password
            or parsed.port not in (None, 80, 443)):
        raise SearchError("仅支持公开 HTTP 或 HTTPS 网页。")
    try:
        addresses = socket.getaddrinfo(parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80),
                                       type=socket.SOCK_STREAM)
        ips = list(dict.fromkeys(entry[4][0] for entry in addresses))
        if not ips or any(not ipaddress.ip_address(ip).is_global or ipaddress.ip_address(ip).is_multicast for ip in ips):
            raise ValueError
    except (OSError, ValueError):
        raise SearchError("网页地址无法解析为公开网络地址。") from None
    return parsed, ips[0]


def read_webpage(url):
    """读取公开网页并提取正文，逐次校验重定向目标。"""
    current = url
    try:
        with httpx.Client(timeout=15, follow_redirects=False, trust_env=False) as client:
            for _ in range(5):
                parsed, ip = _public_target(current)
                target = httpx.URL(current).copy_with(host=ip)
                with client.stream("GET", target, headers={"Host": parsed.netloc, "User-Agent": "FiReT/1.0"},
                                   extensions={"sni_hostname": parsed.hostname}) as response:
                    if response.is_redirect:
                        location = response.headers.get("location")
                        if not location:
                            raise SearchError("网页重定向缺少目标地址。")
                        current = urljoin(current, location)
                        continue
                    response.raise_for_status()
                    content_type = response.headers.get("content-type", "").lower()
                    if "html" not in content_type and "text/plain" not in content_type:
                        raise SearchError("该地址不是可读取的文本网页。")
                    data = bytearray()
                    for chunk in response.iter_bytes():
                        data.extend(chunk)
                        if len(data) > 2 * 1024 * 1024:
                            raise SearchError("网页超过读取大小限制。")
                    html = bytes(data)
                    metadata = extract(html, url=current, output_format="json", with_metadata=True,
                                       include_comments=False, favor_precision=True)
                    if not metadata:
                        raise SearchError("未能提取网页正文。")
                    doc = json.loads(metadata)
                    return dict(url=current, title=doc.get("title"), published_at=doc.get("date"),
                                text=(doc.get("text") or "")[:12000],
                                fetched_at=datetime.now(timezone.utc).isoformat())
    except (httpx.HTTPError, ValueError):
        raise SearchError("网页读取失败。") from None
    raise SearchError("网页重定向次数过多。")
