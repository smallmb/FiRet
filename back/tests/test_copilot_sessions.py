"""使用临时数据库和本地模拟模型验证会话，不访问外部服务。"""
import json
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.entrypoints.api import chart_copilot_routes as routes
from app.modules import copilot_sessions as sessions
from test_chart_copilot import ModelHandler


class CopilotSessionTests(TestCase):
    def setUp(self):
        temporary = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(sessions, "DATABASE", Path(temporary) / "sessions.sqlite3"))
        app = FastAPI()
        app.include_router(routes.router)
        self.client = self.enterContext(TestClient(app, client=("127.0.0.1", 23456), headers={
            "Origin": "http://127.0.0.1:5174", "X-FiReT-Copilot": "1",
        }))

    def test_stream_restore_archive_and_delete(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), ModelHandler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        config = SimpleNamespace(configured=True, validate=lambda: None, api_key="fixture", model="fixture",
                                 base_url=f"http://127.0.0.1:{server.server_port}/v1")

        async def title(thread_id, question, config):
            sessions.set_title(thread_id, "行情走势分析")

        thread_id = str(uuid4())
        user = {"id": "user-1", "role": "user", "parts": [{"type": "text", "text": "分析当前走势"}]}
        body = {"thread_id": thread_id, "page": {"path": "/markets/", "title": "市场", "content": "行情"},
                "messages": [user]}
        with patch.object(routes, "load_config", return_value=config), patch.object(routes, "generate_title", title):
            response = self.client.post("/api/v1/assistant", json=body)
        self.assertEqual(response.status_code, 200)
        events = [json.loads(line[6:]) for line in response.text.splitlines()
                  if line.startswith("data: {")]
        answer_id = next(event["messageId"] for event in events if event["type"] == "start")
        restored = self.client.get("/api/v1/copilot/threads/" + thread_id).json()
        self.assertEqual(restored["title"], "行情走势分析")
        self.assertEqual(restored["messages"][0], user)
        self.assertEqual(restored["messages"][1]["id"], answer_id)
        self.assertEqual(restored["messages"][1]["parts"][0]["text"], "趋势分析")
        endpoint = "/api/v1/copilot/threads/" + thread_id
        self.assertEqual(self.client.patch(endpoint, json={"archived": True}).status_code, 204)
        self.assertEqual(self.client.get(endpoint).json()["archived"], 1)
        self.assertEqual(self.client.patch(endpoint, json={"archived": False}).status_code, 204)
        self.assertEqual(self.client.delete(endpoint, headers={"Origin": "https://example.invalid"}).status_code, 403)
        self.assertEqual(self.client.delete(endpoint).status_code, 204)
        self.assertEqual(self.client.get(endpoint).status_code, 404)
        self.assertEqual(self.client.get("/api/v1/copilot/threads").json()["threads"], [])

    def test_message_delete_and_regenerate(self):
        # 使用临时会话验证消息删除和旧回复分支替换。
        server = ThreadingHTTPServer(("127.0.0.1", 0), ModelHandler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        config = SimpleNamespace(configured=True, validate=lambda: None, api_key="fixture", model="fixture",
                                 base_url=f"http://127.0.0.1:{server.server_port}/v1")
        thread_id = str(uuid4())
        first = {"id": "first", "role": "user", "parts": [{"type": "text", "text": "分析走势"}]}
        second = {"id": "second", "role": "user", "parts": [{"type": "text", "text": "继续分析"}]}
        endpoint = "/api/v1/copilot/threads/" + thread_id
        body = {"thread_id": thread_id, "page": {"path": "/markets/", "title": "市场"}, "messages": [first]}

        async def title(thread_id, question, config):
            sessions.set_title(thread_id, "走势分析")

        with patch.object(routes, "load_config", return_value=config), patch.object(routes, "generate_title", title):
            self.assertEqual(self.client.post("/api/v1/assistant", json=body).status_code, 200)
            messages = self.client.get(endpoint).json()["messages"]
            body["messages"] = [*messages, second]
            self.assertEqual(self.client.post("/api/v1/assistant", json=body).status_code, 200)
            body.update(messages=[first], trigger="regenerate-message")
            self.assertEqual(self.client.post("/api/v1/assistant", json=body).status_code, 200)
        messages = self.client.get(endpoint).json()["messages"]
        self.assertEqual([message["role"] for message in messages], ["user", "assistant"])
        self.assertEqual(self.client.delete(endpoint + "/messages/first", headers={"Origin": "https://example.invalid"}).status_code, 403)
        self.assertEqual(self.client.delete(endpoint + "/messages/first").status_code, 204)
        self.assertEqual(self.client.delete(endpoint + "/messages/first").status_code, 204)
        self.assertEqual(len(self.client.get(endpoint).json()["messages"]), 1)
