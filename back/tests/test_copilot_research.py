"""验证技能目录、TA-Lib 和代理工具调用链。"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from time import sleep
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4
import json

import numpy as np
import pandas as pd
import talib
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.entrypoints.api import chart_copilot_routes as routes
from app.modules import copilot_sessions as sessions
from app.modules.copilot_research.catalog import AGENTS, load_skills
from app.modules.copilot_research.data import indicators


class ToolModel(BaseHTTPRequestHandler):
    """首轮请求代理，代理返回后由主模型整理答案。"""
    stream_delay = 0
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.requests.append(body)
        if not body.get("stream"):
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"id": "agent", "object": "chat.completion", "created": 1,
                "model": "fixture", "choices": [{"index": 0, "message": {
                    "role": "assistant", "content": "量化研究结果"}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}).encode())
            return
        has_result = any(message["role"] == "tool" for message in body["messages"])
        delta = ({"content": "研究完成"} if has_result else {"tool_calls": [{"index": 0, "id": "call_1",
            "type": "function", "function": {"name": "run_agent", "arguments":
                json.dumps({"agent": "quant", "brief": "分析走势", "skill": "technical-analysis"})}}]})
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        # 模拟兼容接口返回的思考增量和工具调用。
        deltas = [(delta, None)] if has_result else [
            ({"reasoning_content": "先核对价格数据。"}, None),
            ({"reasoning_content": "再分析走势。"}, None),
            (delta, None),
        ]
        for part, finish in [*deltas, ({}, "stop" if has_result else "tool_calls")]:
            event = {"id": "fixture", "object": "chat.completion.chunk", "created": 1,
                     "model": "fixture", "choices": [{"index": 0, "delta": part, "finish_reason": finish}]}
            self.wfile.write(("data: " + json.dumps(event) + "\n\n").encode())
            self.wfile.flush()
            if self.stream_delay:
                sleep(self.stream_delay)
        self.wfile.write(b"data: [DONE]\n\n")

    def log_message(self, *_):
        pass


class ResearchTests(TestCase):
    def test_catalog_and_talib(self):
        skills = load_skills()
        self.assertEqual(len(skills), 12)
        self.assertTrue(all(s["agent"] in AGENTS for s in skills.values()))
        close = np.arange(1, 251, dtype=float)
        frame = pd.DataFrame({"close": close, "high": close + 1, "low": close - 1})
        result = indicators(frame)
        self.assertEqual(result["SMA200"]["latest"], round(talib.SMA(close, 200)[-1], 6))
        self.assertEqual(result["RSI14"]["latest"], 100)
        self.assertIsNone(indicators(frame.head(10))["SMA20"]["latest"])

    def test_delegation_stream_and_restore(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), ToolModel)
        server.requests = []
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        temp = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(sessions, "DATABASE", Path(temp) / "test.sqlite3"))
        config = SimpleNamespace(configured=True, validate=lambda: None, api_key="fixture", model="fixture",
                                 base_url=f"http://127.0.0.1:{server.server_port}/v1")
        async def title(*_):
            pass
        self.enterContext(patch.object(routes, "load_config", return_value=config))
        self.enterContext(patch.object(routes, "generate_title", title))
        app = FastAPI()
        app.include_router(routes.router)
        client = self.enterContext(TestClient(app, client=("127.0.0.1", 1234), headers={
            "Origin": "http://127.0.0.1:5174", "X-FiReT-Copilot": "1"}))
        thread_id = str(uuid4())
        response = client.post("/api/v1/assistant", json={"thread_id": thread_id, "skill_id": "technical-analysis",
            "reasoning_effort": "high",
            "chart": {"symbol": "SSE:600000", "name": "浦发银行", "timeframe": "1D", "currency": "CNY"},
            "messages": [{"id": "u1", "role": "user", "parts": [{"type": "text", "text": "分析走势"}]}]})
        self.assertEqual(response.status_code, 200)
        self.assertIn("tool-output-available", response.text)
        self.assertIn("研究完成", response.text)
        self.assertEqual(len(server.requests), 3)
        self.assertTrue(all(request["reasoning_effort"] == "high" for request in server.requests))
        self.assertIn("technical_indicators", json.dumps(server.requests[1].get("tools", [])))
        saved = client.get("/api/v1/copilot/threads/" + thread_id).json()["messages"][-1]["parts"]
        self.assertTrue(any(part.get("type") == "reasoning" and part["state"] == "done"
                            and part["text"] == "先核对价格数据。再分析走势。" for part in saved))
        self.assertTrue(any(part.get("type") == "tool-run_agent" and part["state"] == "output-available"
                            for part in saved))
