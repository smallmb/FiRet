"""安全加固、跨平台加密、SQLite WAL、SSRF 校验与事件解读过滤测试。"""
from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field, SecretStr

import main as app_main
from app.adapters.news_model_config import ModelConfig, ModelUnavailable
from app.adapters.web_search import SearchConfig
from app.entrypoints.api import chart_copilot_routes as copilot_routes
from app.entrypoints.api import health_routes
from app.entrypoints.api import local_settings
from app.modules import copilot_sessions as sessions
from app.modules.news.event_agent import read_direction
from app.platform import protected_file


class ProtectedFileTests(unittest.TestCase):
    def test_fernet_master_key_roundtrip_and_wrong_key(self):
        with TemporaryDirectory() as folder:
            target = Path(folder) / "cred.bin"
            with patch.dict(os.environ, {"FIRET_MASTER_KEY": "test-master-secret-key"}, clear=False):
                self.assertEqual(
                    protected_file.storage_backend_info(),
                    {"mode": "master_key", "cross_platform": True},
                )
                protected_file.write_protected(target, b"super-secret-token")
                raw = target.read_bytes()
                self.assertTrue(raw.startswith(protected_file.FERNET_PREFIX))
                self.assertNotIn(b"super-secret-token", raw)
                self.assertEqual(protected_file.crypt(raw, False), b"super-secret-token")

            with patch.dict(os.environ, {"FIRET_MASTER_KEY": "wrong-master-secret"}, clear=False):
                with self.assertRaises(RuntimeError):
                    protected_file.crypt(raw, False)

    def test_local_keyfile_fallback_on_non_windows(self):
        with TemporaryDirectory() as folder:
            keyfile = Path(folder) / "secrets" / ".master.key"
            cred_path = Path(folder) / "secrets" / "news-model.dpapi"
            env = {k: v for k, v in os.environ.items() if k != "FIRET_MASTER_KEY"}
            with (
                patch.dict(os.environ, env, clear=True),
                patch.object(protected_file, "LOCAL_KEY_PATH", keyfile),
                patch.object(protected_file.os, "name", "posix"),
            ):
                self.assertEqual(
                    protected_file.storage_backend_info(),
                    {"mode": "local_keyfile", "cross_platform": True},
                )
                protected_file.write_protected(cred_path, b"linux-secret")
                self.assertTrue(keyfile.exists())
                blob = cred_path.read_bytes()
                self.assertTrue(blob.startswith(protected_file.FERNET_PREFIX))
                self.assertEqual(protected_file.crypt(blob, False), b"linux-secret")
                # 非 Windows 环境拒绝无 Fernet 前缀的旧 DPAPI 密文并给出明确错误。
                with self.assertRaises(RuntimeError):
                    protected_file.crypt(b"legacy-dpapi-blob", False)

    @unittest.skipUnless(os.name == "nt", "Windows DPAPI 兼容验证")
    def test_windows_dpapi_backwards_compatibility_with_master_key(self):
        env_without_master = {k: v for k, v in os.environ.items() if k != "FIRET_MASTER_KEY"}
        with patch.dict(os.environ, env_without_master, clear=True):
            self.assertEqual(
                protected_file.storage_backend_info(),
                {"mode": "dpapi", "cross_platform": False},
            )
            dpapi_blob = protected_file.crypt(b"legacy-windows-secret", True)
            self.assertFalse(dpapi_blob.startswith(protected_file.FERNET_PREFIX))
            self.assertEqual(protected_file.crypt(dpapi_blob, False), b"legacy-windows-secret")

        # 配置 FIRET_MASTER_KEY 后，新写入走 Fernet，但历史 DPAPI 密文仍可无缝解密。
        with patch.dict(os.environ, {"FIRET_MASTER_KEY": "docker-migration-key"}, clear=False):
            self.assertEqual(protected_file.crypt(dpapi_blob, False), b"legacy-windows-secret")
            fernet_blob = protected_file.crypt(b"new-fernet-secret", True)
            self.assertTrue(fernet_blob.startswith(protected_file.FERNET_PREFIX))
            self.assertEqual(protected_file.crypt(fernet_blob, False), b"new-fernet-secret")


class CopilotSessionWalTests(unittest.TestCase):
    def test_sqlite_wal_mode_and_repeated_concurrent_writes(self):
        with TemporaryDirectory() as folder:
            db_path = Path(folder) / "copilot.sqlite3"
            with patch.object(sessions, "DATABASE", db_path):
                thread_id = str(uuid4())
                self.assertTrue(sessions.begin_thread(thread_id))
                self.assertIn(db_path.resolve(), sessions._INITIALIZED_PATHS)

                with closing(sqlite3.connect(db_path)) as conn:
                    mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
                self.assertEqual(mode.lower(), "wal")

                def write_msg(index: int):
                    sessions.save_message(
                        thread_id,
                        {"id": f"m-{index}", "role": "user", "parts": [{"type": "text", "text": f"msg {index}"}]},
                    )

                with ThreadPoolExecutor(max_workers=4) as pool:
                    list(pool.map(write_msg, range(20)))

                # 更新同一消息编号应覆盖内容而不产生重复行。
                sessions.save_message(
                    thread_id,
                    {"id": "m-0", "role": "user", "parts": [{"type": "text", "text": "updated"}]},
                )
                restored = sessions.get_thread(thread_id)
                self.assertIsNotNone(restored)
                self.assertEqual(len(restored["messages"]), 20)
                updated = next(m for m in restored["messages"] if m["id"] == "m-0")
                self.assertEqual(updated["parts"][0]["text"], "updated")


class _SecretTestPayload(BaseModel):
    api_key: SecretStr = Field(min_length=8, max_length=64)
    password: str = Field(min_length=8)
    token: str = Field(min_length=8)
    secret: str = Field(min_length=8)
    count: int


class LocalSettingsAndValidationTests(unittest.TestCase):
    def _build_guard_app(self) -> FastAPI:
        app = FastAPI()
        router = APIRouter()

        @router.get("/probe")
        def read_probe(request: Request):
            local_settings.guard(request, mutation=False)
            return {"ok": True}

        @router.put("/probe")
        def write_probe(request: Request):
            local_settings.guard(request, mutation=True)
            return {"ok": True}

        @router.post("/copilot-probe")
        def copilot_probe(request: Request):
            copilot_routes.session_guard(request, write=True)
            return {"ok": True}

        app.include_router(router)
        return app

    def test_default_loopback_and_allowed_origins_env(self):
        app = self._build_guard_app()
        with patch.dict(os.environ, {"FIRET_ALLOW_PRIVATE_NETWORK": "0", "FIRET_ALLOWED_ORIGINS": ""}, clear=False):
            with TestClient(app, client=("172.18.0.5", 1234)) as docker_client:
                self.assertEqual(docker_client.get("/probe").status_code, 403)
            with TestClient(app, client=("127.0.0.1", 1234)) as local_client:
                self.assertEqual(
                    local_client.put(
                        "/probe",
                        headers={"Origin": "http://localhost:8080", "X-FiReT-Settings": "1"},
                    ).status_code,
                    403,
                )

        with patch.dict(
            os.environ,
            {"FIRET_ALLOW_PRIVATE_NETWORK": "0", "FIRET_ALLOWED_ORIGINS": "http://localhost:8080, http://127.0.0.1:8080/"},
            clear=False,
        ):
            self.assertIn("http://localhost:8080", local_settings.allowed_origins())
            self.assertIn("http://127.0.0.1:8080", local_settings.allowed_origins())
            with TestClient(app, client=("127.0.0.1", 1234)) as local_client:
                self.assertEqual(
                    local_client.put(
                        "/probe",
                        headers={"Origin": "http://localhost:8080", "X-FiReT-Settings": "1"},
                    ).status_code,
                    200,
                )

    def test_docker_private_network_same_origin_and_header_enforcement(self):
        app = self._build_guard_app()
        with patch.dict(os.environ, {"FIRET_ALLOW_PRIVATE_NETWORK": "1", "FIRET_ALLOWED_ORIGINS": ""}, clear=False):
            with TestClient(app, client=("172.18.0.5", 1234)) as nginx_client:
                # 反向代理同源请求 + 专用请求头允许写入。
                self.assertEqual(
                    nginx_client.put(
                        "/probe",
                        headers={
                            "Host": "firet.internal:8080",
                            "Origin": "http://firet.internal:8080",
                            "X-FiReT-Settings": "1",
                        },
                    ).status_code,
                    200,
                )
                # 默认端口归一化 (http:80) 匹配同源。
                self.assertEqual(
                    nginx_client.post(
                        "/copilot-probe",
                        headers={
                            "Host": "firet.internal:80",
                            "Origin": "http://firet.internal",
                            "X-FiReT-Copilot": "1",
                        },
                    ).status_code,
                    200,
                )
                # 缺少专用请求头仍拦截。
                self.assertEqual(
                    nginx_client.put(
                        "/probe",
                        headers={"Host": "firet.internal:8080", "Origin": "http://firet.internal:8080"},
                    ).status_code,
                    403,
                )
                # 跨源 Origin 不匹配 Host 仍拦截。
                self.assertEqual(
                    nginx_client.put(
                        "/probe",
                        headers={
                            "Host": "firet.internal:8080",
                            "Origin": "https://evil.invalid",
                            "X-FiReT-Settings": "1",
                        },
                    ).status_code,
                    403,
                )
            # 公网和链路本地地址即便开启内网模式也必须拦截。
            for forbidden_ip in ("93.184.216.34", "169.254.169.254"):
                with TestClient(app, client=(forbidden_ip, 1234)) as blocked:
                    self.assertEqual(blocked.get("/probe").status_code, 403)

    def test_global_validation_error_redacts_secrets(self):
        app = FastAPI()
        app.add_exception_handler(RequestValidationError, app_main.validation_exception_handler)

        @app.post("/secret-test")
        def endpoint(payload: _SecretTestPayload):
            return {"ok": True}

        with TestClient(app) as client:
            leaked_key = "sk-short"
            leaked_secret = "s-bad"
            leaked_pw = "pw-123"
            leaked_tok = "tok-99"
            oversized_key = "k" * 70
            response = client.post(
                "/secret-test",
                json={
                    "api_key": oversized_key,
                    "password": leaked_pw,
                    "token": leaked_tok,
                    "secret": leaked_secret,
                    "count": "not-an-int",
                },
            )
            self.assertEqual(response.status_code, 422)
            for forbidden in (oversized_key, leaked_pw, leaked_tok, leaked_secret):
                self.assertNotIn(forbidden, response.text)
            detail = response.json()["detail"]
            self.assertTrue(any(item.get("input") == "[REDACTED]" for item in detail))
            self.assertEqual(len(detail), 5)

            # 畸形 JSON 也不应把原始密钥文本回显到错误中。
            malformed = client.post(
                "/secret-test",
                content=f'{{"api_key": "{leaked_key}"'.encode(),
                headers={"Content-Type": "application/json"},
            )
            self.assertEqual(malformed.status_code, 422)
            self.assertNotIn(leaked_key, malformed.text)

        # 验证 main.app 已挂接脱敏处理器与扶摇 Pydantic 模型。
        with TestClient(
            app_main.app,
            client=("127.0.0.1", 1234),
            headers={"Origin": "http://127.0.0.1:5174", "X-FiReT-Settings": "1"},
        ) as main_client:
            oversized = "secret-fuyao-key-" * 40
            resp = main_client.put("/api/v1/settings/fuyao", json={"api_key": oversized})
            self.assertEqual(resp.status_code, 422)
            self.assertNotIn(oversized, resp.text)
            self.assertIn("[REDACTED]", resp.text)

    def test_health_runtime_metadata(self):
        class DummyConn:
            def execute(self, *_args, **_kwargs):
                return None

        class DummyEngine:
            @contextmanager
            def connect(self):
                yield DummyConn()

        app = FastAPI()
        app.include_router(health_routes.router)
        with (
            patch.object(health_routes, "get_engine", return_value=DummyEngine()),
            patch.dict(os.environ, {"FIRET_COPILOT_MAX_CONCURRENCY": "6", "FIRET_DOCKER": "1"}, clear=False),
            TestClient(app) as client,
        ):
            response = client.get("/api/v1/health")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["service"], "market-news-backend")
        self.assertEqual(body["dependencies"], {"database": "ok"})
        self.assertEqual(body["runtime"]["copilot_max_concurrency"], 6)
        self.assertTrue(body["runtime"]["docker"])
        self.assertIn(body["runtime"]["credential_storage"], {"master_key", "dpapi", "local_keyfile"})


class SsrfValidationTests(unittest.TestCase):
    def test_model_config_blocks_private_and_metadata_ips_by_default(self):
        blocked_urls = (
            "https://169.254.169.254/v1",
            "https://10.0.0.8/v1",
            "https://172.16.0.5/v1",
            "https://172.31.255.254/v1",
            "https://192.168.1.50/v1",
            "https://127.0.0.1/v1",
            "https://[::1]/v1",
            "https://[fe80::1]/v1",
            "https://[::ffff:169.254.169.254]/v1",
            "https://224.0.0.1/v1",
            "https://0.0.0.0/v1",
            "http://127.0.0.1:11434/v1",
        )
        with patch.dict(os.environ, {"FIRET_ALLOW_LOCAL_LLM": "0"}, clear=False):
            for url in blocked_urls:
                with self.subTest(url=url):
                    with self.assertRaises(ModelUnavailable):
                        ModelConfig(base_url=url, api_key="valid-key", model="gpt-4o").validate()
            # 合法公网 HTTPS 允许。
            ModelConfig(base_url="https://api.example.com/v1", api_key="valid-key", model="gpt-4o").validate()
            ModelConfig(base_url="https://93.184.216.34/v1", api_key="valid-key", model="gpt-4o").validate()

    def test_model_config_allows_local_llm_when_opted_in_but_still_blocks_metadata(self):
        with patch.dict(os.environ, {"FIRET_ALLOW_LOCAL_LLM": "1"}, clear=False):
            for url in (
                "http://127.0.0.1:11434/v1",
                "http://localhost:8000/v1",
                "http://ollama:11434/v1",
                "http://172.18.0.5:8000/v1",
                "http://192.168.1.50:8000/v1",
                "https://10.0.0.5/v1",
            ):
                with self.subTest(allowed=url):
                    ModelConfig(base_url=url, api_key="local-key", model="qwen").validate()

            for url in (
                "http://169.254.169.254/v1",
                "https://169.254.169.254/v1",
                "http://[fe80::1]/v1",
                "http://[::ffff:169.254.169.254]/v1",
                "http://224.0.0.1/v1",
                "http://0.0.0.0/v1",
                "http://metadata.google.internal/v1",
            ):
                with self.subTest(blocked=url):
                    with self.assertRaises(ModelUnavailable):
                        ModelConfig(base_url=url, api_key="local-key", model="qwen").validate()

    def test_search_config_blocks_metadata_ips_while_allowing_local_searxng(self):
        for url in (
            "http://127.0.0.1:8888",
            "http://localhost:8080",
            "http://searxng:8080",
            "http://172.18.0.4:8080",
        ):
            with self.subTest(allowed=url):
                self.assertEqual(SearchConfig(base_url=url).base_url, url)

        for url in (
            "http://169.254.169.254",
            "http://169.254.169.254/latest/meta-data",
            "http://169.254.10.20:8080",
            "http://[fe80::1]:8080",
            "http://[::ffff:169.254.169.254]",
            "http://metadata.google.internal",
        ):
            with self.subTest(blocked=url):
                with self.assertRaises(ValueError):
                    SearchConfig(base_url=url)


class CopilotConcurrencyAndValidationTests(unittest.TestCase):
    def test_copilot_concurrency_limit_returns_429_when_saturated(self):
        app = FastAPI()
        app.include_router(copilot_routes.router)
        config = SimpleNamespace(
            configured=True,
            validate=lambda: None,
            api_key="fixture",
            model="fixture",
            base_url="http://127.0.0.1:9999/v1",
        )
        body = {
            "page": {"path": "/markets/", "title": "市场"},
            "messages": [{"id": "u1", "role": "user", "parts": [{"type": "text", "text": "分析"}]}],
        }
        saturated = asyncio.Semaphore(1)
        saturated._value = 0
        with (
            patch.dict(os.environ, {"FIRET_COPILOT_MAX_CONCURRENCY": "1"}, clear=False),
            patch.object(copilot_routes, "load_config", return_value=config),
            patch.object(copilot_routes, "_copilot_semaphore", saturated),
            patch.object(copilot_routes, "_copilot_limit", 1),
            patch.object(copilot_routes, "_copilot_in_flight", 1),
            TestClient(
                app,
                client=("127.0.0.1", 23456),
                headers={"Origin": "http://127.0.0.1:5174", "X-FiReT-Copilot": "1"},
            ) as client,
        ):
            response = client.post("/api/v1/assistant", json=body)
            self.assertEqual(response.status_code, 429)
            self.assertIn("当前并发研究请求过多", response.json()["detail"])

    def test_copilot_pydantic_models_and_guard_order(self):
        app = FastAPI()
        app.include_router(copilot_routes.router)
        thread_id = str(uuid4())
        with TestClient(app, client=("127.0.0.1", 23456)) as unauth_client:
            # 缺少本机来源和专用请求头，先返回 403。
            self.assertEqual(
                unauth_client.patch(f"/api/v1/copilot/threads/{thread_id}", json={"archived": "yes"}).status_code,
                403,
            )
            self.assertEqual(
                unauth_client.post("/api/v1/copilot/suggestions", json={"prompt": "   "}).status_code,
                403,
            )
        with TestClient(
            app,
            client=("127.0.0.1", 23456),
            headers={"Origin": "http://127.0.0.1:5174", "X-FiReT-Copilot": "1"},
        ) as auth_client:
            self.assertEqual(
                auth_client.patch(f"/api/v1/copilot/threads/{thread_id}", json={"archived": "true"}).status_code,
                422,
            )
            self.assertEqual(
                auth_client.post("/api/v1/copilot/suggestions", json={"prompt": "   "}).status_code,
                422,
            )


class EventAgentReasonFilterTests(unittest.TestCase):
    def test_preserves_unit_conversion_and_counts_but_blocks_advice_and_bad_quote(self):
        evidence = "甲公司中标10000万元铁路与基建和轨道工程项目，合同已正式签署。"

        class StubAdapter:
            reader = "stub-model"

            def __init__(self, quote: str, reason: str):
                self._quote = quote
                self._reason = reason

            def interpret(self, _prompt, _labels):
                return {"quote": self._quote, "label": "正面", "reason": self._reason}

        # 保留常规单位换算与计数（1亿元 / 3项）。
        preserved = read_direction(
            "甲公司",
            evidence,
            [],
            StubAdapter("甲公司中标10000万元", "公司正式签署约1亿元、涵盖3项工程的中标合同。"),
        )
        self.assertIsNotNone(preserved)
        self.assertEqual(preserved["reason"], "公司正式签署约1亿元、涵盖3项工程的中标合同。")

        # 仍拦截投资建议和股价预测表述。
        for advice in (
            "建议买入该股。",
            "目标价看高至50元。",
            "利好兑现，预计上涨。",
            "看涨后续表现。",
            "预测股价将走强。",
            "建议卖出规避风险。",
        ):
            with self.subTest(advice=advice):
                filtered = read_direction("甲公司", evidence, [], StubAdapter("甲公司中标10000万元", advice))
                self.assertIsNotNone(filtered)
                self.assertEqual(filtered["reason"], "已保留模型方向和可核对的原文摘录。")

        # 非原文摘录仍返回 None。
        bad_quote = read_direction("甲公司", evidence, [], StubAdapter("不存在的摘录", "已披露中标。"))
        self.assertIsNone(bad_quote)


if __name__ == "__main__":
    unittest.main()
