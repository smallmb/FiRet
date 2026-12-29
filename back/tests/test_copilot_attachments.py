"""验证附件、技能和会话保存的完整请求链路。"""
import base64
import json
from io import BytesIO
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
from app.modules.chart_copilot import build_request
from test_chart_copilot import ModelHandler


def file_part(name, media, data):
    """生成 SDK 使用的内嵌文件部分。"""
    encoded = base64.b64encode(data).decode()
    return {"type": "file", "filename": name, "mediaType": media, "url": f"data:{media};base64,{encoded}"}


class CopilotAttachmentTests(TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(sessions, "DATABASE", Path(directory) / "test.sqlite3"))
        app = FastAPI()
        app.include_router(routes.router)
        self.client = self.enterContext(TestClient(app, client=("127.0.0.1", 23456), headers={
            "Origin": "http://127.0.0.1:5174", "X-FiReT-Copilot": "1",
        }))
        self.thread_id = str(uuid4())
        self.body = {"thread_id": self.thread_id, "skill_id": "news-sentiment",
                     "page": {"path": "/news/", "title": "新闻", "content": "新闻列表"},
                     "messages": [{"id": "u1", "role": "user", "parts": [
                         {"type": "text", "text": "分析附件"},
                         file_part("news.csv", "text/csv", "事件,方向\n订单,正面".encode()),
                     ]}]}

    def test_skill_and_attachment_reach_model_and_restore(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), ModelHandler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        config = SimpleNamespace(configured=True, validate=lambda: None, api_key="fixture", model="fixture",
                                 base_url=f"http://127.0.0.1:{server.server_port}/v1")

        async def title(thread_id, question, config):
            sessions.set_title(thread_id, "新闻分析")

        with patch.object(routes, "load_config", return_value=config), patch.object(routes, "generate_title", title):
            response = self.client.post("/api/v1/assistant", json=self.body)
        self.assertEqual(response.status_code, 200)
        request = json.dumps(server.received, ensure_ascii=False)
        self.assertIn("确认事件主体", request)
        self.assertIn("订单,正面", request)
        saved = self.client.get("/api/v1/copilot/threads/" + self.thread_id).json()["messages"][0]
        self.assertEqual(saved["metadata"]["skillId"], "news-sentiment")
        self.assertEqual(saved["parts"][1]["filename"], "news.csv")
        skills = self.client.get("/api/v1/copilot/skills").json()["skills"]
        self.assertEqual(len(skills), 12)
        self.assertTrue(all(skill["goal"] and skill["sections"] and skill["output"] for skill in skills))
        self.assertTrue(all("instructions" not in skill for skill in skills))

    def test_selected_workflow_is_loaded_from_skill_file(self):
        self.body["skill_id"] = "market-overview"
        request = build_request(self.body)
        self.assertIn("所选技能工作流程", request["instructions"])
        self.assertIn("market_snapshot", request["research"]["skills"]["market-overview"]["instructions"])
        self.body["skill_id"] = "technical-analysis"
        request = build_request(self.body)
        self.assertIn("比较价格、成交量、均线与动量", request["instructions"])

    def test_word_content_reaches_model_and_original_is_restored(self):
        from docx import Document

        document = Document()
        document.add_paragraph("经营报告营业收入增长")
        buffer = BytesIO()
        document.save(buffer)
        media = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        self.body["messages"][0]["parts"][1] = file_part("报告.docx", media, buffer.getvalue())
        server = ThreadingHTTPServer(("127.0.0.1", 0), ModelHandler)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        config = SimpleNamespace(configured=True, validate=lambda: None, api_key="fixture", model="fixture",
                                 base_url=f"http://127.0.0.1:{server.server_port}/v1")

        async def title(thread_id, question, config):
            pass

        with patch.object(routes, "load_config", return_value=config), patch.object(routes, "generate_title", title):
            response = self.client.post("/api/v1/assistant", json=self.body)
        self.assertEqual(response.status_code, 200)
        self.assertIn("经营报告营业收入增长", json.dumps(server.received, ensure_ascii=False))
        saved = self.client.get("/api/v1/copilot/threads/" + self.thread_id).json()["messages"][0]
        self.assertEqual(saved["parts"][1]["mediaType"], media)
        self.assertEqual(saved["parts"][1]["filename"], "报告.docx")

    def test_rejects_remote_files_unknown_skills_and_too_many_files(self):
        self.body["messages"][0]["parts"].append({"type": "file", "mediaType": "image/png", "url": "https://example.invalid/a.png"})
        self.assertEqual(self.client.post("/api/v1/assistant", json=self.body).status_code, 400)
        self.body["messages"][0]["parts"].pop()
        self.body["skill_id"] = "unknown"
        self.assertEqual(self.client.post("/api/v1/assistant", json=self.body).status_code, 400)
        self.body["skill_id"] = None
        self.body["messages"][0]["parts"] += [file_part("a.txt", "text/plain", b"a")] * 3
        self.assertEqual(self.client.post("/api/v1/assistant", json=self.body).status_code, 400)
