"""验证联网搜索协议、网页提取与公开地址限制。"""
import socket
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

import httpx
from fastapi import FastAPI

from app.adapters import web_search as search
from app.entrypoints.api.web_search_routes import router


class WebSearchTests(unittest.TestCase):
    def test_settings_round_trip(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(search, "SETTINGS", Path(folder) / "search.json"):
            self.assertEqual(search.load_config().base_url, "")
            config = search.SearchConfig(base_url="http://127.0.0.1:8080/")
            search.save_config(config)
            self.assertEqual(search.load_config().base_url, "http://127.0.0.1:8080")
            with self.assertRaises(ValueError):
                search.SearchConfig(base_url="file:///tmp/search")

    def test_searxng_response_and_errors(self):
        response = httpx.Response(200, request=httpx.Request("GET", "http://localhost/search"), json={
            "results": [{"title": "公司公告", "url": "https://example.com/news", "content": "<b>摘要</b>",
                         "publishedDate": "2026-12-20", "engine": "test"}]})
        with patch.object(search.httpx, "get", return_value=response) as get:
            result = search.web_search("公司", "news", search.SearchConfig(base_url="http://localhost:8080"))
        self.assertEqual(result["results"][0]["snippet"], "摘要")
        self.assertEqual(get.call_args.kwargs["params"]["format"], "json")
        self.assertEqual(get.call_args.kwargs["params"]["categories"], "news")
        with self.assertRaises(search.SearchError):
            search.web_search("公司", config=search.SearchConfig())

    def test_search_over_http(self):
        # 使用本机协议模拟服务验证实际查询参数和 JSON 响应。
        class SearchHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                from urllib.parse import parse_qs

                query = parse_qs(urlsplit(self.path).query)
                self.send_response(200 if query.get("format") == ["json"] else 400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"results":[{"title":"Report","url":"https://example.com/news"}]}')

            def log_message(self, format, *args):
                pass

        with HTTPServer(("127.0.0.1", 0), SearchHandler) as server:
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                config = search.SearchConfig(base_url=f"http://127.0.0.1:{server.server_port}")
                self.assertEqual(search.web_search("公司", "news", config)["results"][0]["title"], "Report")
            finally:
                server.shutdown()
                worker.join()

    def test_private_addresses_are_rejected(self):
        addresses = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 80))]
        with patch.object(search.socket, "getaddrinfo", return_value=addresses):
            with self.assertRaises(search.SearchError):
                search._public_target("http://example.com/")
        for url in ("file:///etc/passwd", "http://user:pass@example.com/", "http://example.com:8080/"):
            with self.assertRaises(search.SearchError):
                search._public_target(url)

    def test_extract_public_page(self):
        html = ("<html><head><title>公司公告</title></head><body><article><p>" +
                "公司公布年度经营情况，营业收入与经营现金流的变化见公告正文。" * 25 +
                "</p></article></body></html>").encode()
        transport = httpx.MockTransport(lambda request: httpx.Response(
            200, headers={"content-type": "text/html; charset=utf-8"}, content=html))
        client = httpx.Client(transport=transport)
        with patch.object(search.httpx, "Client", return_value=client), patch.object(
            search, "_public_target", return_value=(urlsplit("https://example.com/news"), "93.184.216.34")
        ):
            result = search.read_webpage("https://example.com/news")
        self.assertIn("营业收入", result["text"])

    def test_settings_routes(self):
        import asyncio

        async def exercise():
            app = FastAPI()
            app.include_router(router)
            transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 1234))
            async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
                path = "/api/v1/settings/web-search"
                body = {"base_url": "http://127.0.0.1:8888"}
                self.assertEqual((await client.put(path, json=body)).status_code, 403)
                headers = {"Origin": "http://127.0.0.1:5174", "X-FiReT-Settings": "1"}
                self.assertEqual((await client.put(path, json=body, headers=headers)).status_code, 200)
                self.assertEqual((await client.get(path)).json(), body)

        with tempfile.TemporaryDirectory() as folder, patch.object(search, "SETTINGS", Path(folder) / "search.json"):
            asyncio.run(exercise())


if __name__ == "__main__":
    unittest.main()
