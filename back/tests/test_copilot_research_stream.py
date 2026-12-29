"""使用本地模型替身验证研究步数耗尽时仍输出结论。"""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess
from threading import Thread
from unittest import TestCase


class RepeatedToolModel(BaseHTTPRequestHandler):
    """持续请求技能，直到执行器要求只输出正文。"""

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.requests.append(body.get("tool_choice"))
        final = body.get("tool_choice") == "none"
        if final:
            self.server.final_messages = body["messages"]
        delta = ({"content": "下周研究结论"} if final else {"tool_calls": [{
            "index": 0, "id": f"call-{len(self.server.requests)}", "type": "function",
            "function": {"name": "use_skill", "arguments": '{"name":"week-ahead"}'},
        }]})
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for value, reason in ((delta, None), ({}, "stop" if final else "tool_calls")):
            event = {"id": "fixture", "object": "chat.completion.chunk", "created": 1,
                     "model": "fixture", "choices": [{"index": 0, "delta": value, "finish_reason": reason}]}
            self.wfile.write(("data: " + json.dumps(event) + "\n\n").encode())
        self.wfile.write(b"data: [DONE]\n\n")

    def log_message(self, *_):
        pass


class ResearchStreamTests(TestCase):
    def test_last_step_summarizes_instead_of_calling_another_tool(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), RepeatedToolModel)
        server.requests = []
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        script = Path(__file__).resolve().parents[1] / "app/adapters/news_ai/chart.mjs"
        env = {**os.environ, "LLM_BASE_URL": f"http://127.0.0.1:{server.server_port}/v1",
               "LLM_API_KEY": "fixture", "LLM_MODEL": "fixture"}
        payload = {"messages": [{"id": "q", "role": "user", "parts": [{"type": "text", "text": "预告下周"}]}],
                   "instructions": "用中文回答", "research": {
                       "skills": {"week-ahead": {"agent": "macro", "instructions": "预告"}},
                       "agents": {"macro": {"name": "市场研究", "tools": [], "instructions": "研究市场"}},
                       "context": {},
                   }}
        result = subprocess.run(["node", str(script)], input=json.dumps(payload, ensure_ascii=False),
                                capture_output=True, encoding="utf-8", env=env, timeout=30, check=True)
        self.assertEqual(len(server.requests), 8)
        self.assertEqual(server.requests[-1], "none")
        self.assertIn("研究工具已执行", json.dumps(server.final_messages, ensure_ascii=False))
        self.assertIn("week-ahead", json.dumps(server.final_messages, ensure_ascii=False))
        self.assertIn("text-delta", result.stdout)
        self.assertIn("下周研究结论", result.stdout)
