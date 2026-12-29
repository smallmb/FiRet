"""用回环模拟服务跑真实的 Python、Node、Vercel AI SDK 调用链，不访问付费接口。"""
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from threading import Thread
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from app.adapters.news_models import ModelUnavailable, NewsAPI
from app.modules.news.event_agent import analyze_event


class CompatibleHandler(BaseHTTPRequestHandler):
    """仅接收测试进程生成的合成新闻和假密钥。"""

    def log_message(self, *args):
        # 禁止将模拟请求打到测试日志。
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.calls.append((self.path, self.headers.get("Authorization"), body))
        status = 200
        if body["model"] == "denied":
            status = 401
            response = {"error": {"message": "不应暴露的上游响应"}}
        elif self.path == "/v1/embeddings":
            rows = [{"index": i, "embedding": [1., 0.] if i < len(body["input"]) - 6 else [0., 1.]}
                    for i in range(len(body["input"]))]
            response = {"data": rows[::-1] if body["model"] == "reversed" else rows, "usage": {"prompt_tokens": 5}}
        else:
            answer = dict(actor="甲公司", role="目标公司", event_type="major_contract", direction=1,
                          status="已确认", evidence="甲公司中标", reason="已披露中标项目")
            if body["model"] == "unsupported-label":
                answer["direction"] = 42
            message = dict(role="assistant", content=json.dumps(answer, ensure_ascii=False))
            response = dict(choices=[dict(index=0, message=message, finish_reason="stop")])
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(response).encode())


class NewsAPITest(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), CompatibleHandler)
        Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.addClassCleanup(cls.server.server_close)
        cls.addClassCleanup(cls.server.shutdown)

    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.enterContext(patch("app.adapters.news_model_config.PATH", Path(folder) / "test.dpapi"))
        self.server.calls = []
        env = patch.dict(os.environ, LLM_PROVIDER="openai-compatible", LLM_MODEL="reader",
                         LLM_API_KEY="test-key", LLM_EMBEDDING_MODEL="", LLM_BASE_URL="https://test.invalid/v1")
        env.start()
        self.addCleanup(env.stop)
        self.api = NewsAPI()
        # 仅测试实例注入回环地址，不开放生产环境的本机模型配置。
        self.api._base = f"http://127.0.0.1:{self.server.server_port}/v1"
        now = datetime.now(timezone.utc)
        self.target = dict(id="a", title="新订单", evidence="甲公司中标铁路工程",
                           label="正面", published=now, kind="经营订单")
        self.old = dict(self.target, id="b", title="旧订单", evidence="甲公司中标建设工程",
                        published=now - timedelta(days=3))

    def review(self):
        return analyze_event("甲公司", self.target, [self.target, self.old], self.api,
                             cutoff=self.target["published"])

    def test_chat_only(self):
        result = self.review()
        self.assertEqual(result["interpretation"], "正面")
        self.assertIsNone(result["encoder"])
        self.assertEqual(result["history"][0]["id"], "b")
        [(url, auth, body)] = self.server.calls
        self.assertEqual((url, auth, body["model"]), ("/v1/chat/completions", "Bearer test-key", "reader"))
        self.assertEqual(body["response_format"]["type"], "json_object")
        # 历史检索只用于对照，模型只接收本次证据。
        self.assertIn(self.target["evidence"], body["messages"][-1]["content"])
        self.assertNotIn(self.old["evidence"], body["messages"][-1]["content"])
        self.assertEqual(result["assessment"], "正面")
        self.assertEqual(result["actor"], "甲公司")

    def test_optional_embeddings(self):
        self.api.encoder = "vector"
        result = self.review()
        self.assertEqual(result["semantic"], "正面")
        self.assertEqual(result["windows"][0]["score"], 100)
        self.assertEqual(result["history"][0]["similarity"], 100)
        self.assertEqual([row[0] for row in self.server.calls], ["/v1/embeddings", "/v1/chat/completions"])

    def test_embedding_failure_preserves_chat(self):
        self.api.encoder = "denied"
        result = self.review()
        self.assertIsNone(result["encoder"])
        self.assertIn("文本检索", result["warning"])
        self.assertEqual(result["reader"], "reader")

    def test_mismatched_vector_order(self):
        # 不能把错位的向量用于计算情绪方向或相似度。
        self.api.encoder = "reversed"
        with self.assertRaises(ModelUnavailable):
            self.api.encode(["历史事件", "当前事件"])

    def test_chat_error_preserves_history_without_sensitive_details(self):
        self.api.reader = "denied"
        result = self.review()
        self.assertIn("鉴权失败", result["warning"])
        self.assertNotIn("不应暴露", str(result))
        self.assertNotIn("test-key", str(result))
        self.assertTrue(result["history"])
        self.assertIsNone(result["reader"])

    def test_invalid_label(self):
        self.api.reader = "unsupported-label"
        result = self.review()
        self.assertIsNone(result["reader"])
        self.assertTrue(result["warning"])

    def test_disabled_or_incomplete_does_not_start_node(self):
        for settings in (dict(LLM_PROVIDER="disabled"), dict(LLM_API_KEY=""), dict(LLM_MODEL=""),
                         dict(LLM_BASE_URL="http://127.0.0.1:11434/v1")):
            with patch.dict(os.environ, settings), patch("subprocess.run") as run:
                with self.assertRaises(ModelUnavailable):
                    NewsAPI()
                run.assert_not_called()
