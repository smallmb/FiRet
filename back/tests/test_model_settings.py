"""模型配置的本机访问控制、草稿隔离、密钥保护和即时生效测试。"""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.adapters import news_model_config as config
from app.adapters.news_models import NewsAPI, ModelUnavailable
from app.entrypoints.api.model_settings_routes import router


@skipUnless(os.name == "nt", "凭据使用 Windows DPAPI")
class ModelSettingsTests(TestCase):
    url = "/api/v1/settings/models"
    headers = {"Origin": "http://127.0.0.1:5174", "X-FiReT-Settings": "1"}

    def setUp(self):
        # 每个测试独立存储，永不读取或覆盖当前使用者的密钥。
        folder = self.enterContext(TemporaryDirectory())
        self.path = Path(folder) / "settings.dpapi"
        self.enterContext(patch.object(config, "PATH", self.path))
        self.enterContext(patch.dict(os.environ, LLM_PROVIDER="disabled"))
        app = FastAPI()
        app.include_router(router)
        self.client = self.enterContext(TestClient(app, client=("127.0.0.1", 23456), headers=self.headers))
        self.form = dict(base_url="https://example.invalid/v1/", api_key="fixture-private-key", model="chat")

    def test_change_model_reuses_protected_key_and_takes_effect_immediately(self):
        saved = self.client.put(self.url, json=self.form)
        self.assertEqual(saved.status_code, 200)
        self.assertEqual(saved.headers["cache-control"], "no-store")
        self.assertNotIn(self.form["api_key"], saved.text)
        self.assertNotIn(self.form["api_key"].encode(), self.path.read_bytes())
        self.assertEqual(NewsAPI().reader, "chat")
        self.assertNotIn("api_key", self.client.get(self.url).json())
        update = dict(self.form, api_key="", model="new", embedding_model="vector")
        self.assertTrue(self.client.put(self.url, json=update).json()["configured"])
        self.assertEqual(NewsAPI().reader, "new")
        self.assertEqual(NewsAPI().encoder, "vector")
        self.assertEqual(config.load_config().api_key, self.form["api_key"])

    def test_changed_base_cannot_reuse_existing_key(self):
        self.client.put(self.url, json=self.form)
        for path in ("", "/list", "/test"):
            method = self.client.post if path else self.client.put
            result = method(self.url + path, json=dict(self.form, api_key="", base_url="https://other.invalid/v1"))
            self.assertEqual(result.status_code, 400)
            self.assertNotIn(self.form["api_key"], result.text)
        self.assertEqual(config.load_config().base_url, "https://example.invalid/v1")

    def test_discovery_requires_no_selected_model_and_never_saves(self):
        data = [{"id": name} for name in ("reader", "vector", "reader", "", self.form["api_key"])]
        response = httpx.Response(200, json={"data": data}, request=httpx.Request("GET", "https://example.invalid"))
        with patch("app.adapters.news_models.httpx.get", return_value=response) as get:
            result = self.client.post(self.url + "/list", json=dict(self.form, model=""))
        self.assertEqual(result.json(), {"models": ["reader", "vector"]})
        self.assertEqual(get.call_args.args[0], "https://example.invalid/v1/models")
        self.assertEqual(get.call_args.kwargs["headers"]["Authorization"], "Bearer fixture-private-key")
        self.assertFalse(get.call_args.kwargs["follow_redirects"])
        self.assertFalse(self.path.exists())

    def test_test_connection_probes_draft_but_does_not_save_it(self):
        self.client.put(self.url, json=self.form)
        draft = dict(self.form, model="new", api_key="", embedding_model="vector")
        with patch.object(NewsAPI, "interpret", autospec=True) as chat, patch.object(NewsAPI, "encode") as embed:
            response = self.client.post(self.url + "/test", json=draft)
            self.assertIn("elapsed_ms", response.json())
            self.assertEqual(chat.call_args.args[0].reader, "new")
            embed.assert_called_once_with(["连接测试"])
        self.assertEqual(NewsAPI().reader, "chat")

    def test_failure_does_not_echo_upstream_or_request(self):
        with patch("app.adapters.news_models.httpx.get", return_value=httpx.Response(401, text=self.form["api_key"])):
            result = self.client.post(self.url + "/list", json=self.form)
        self.assertEqual(result.status_code, 502)
        self.assertNotIn(self.form["api_key"], result.text)
        invalid = self.client.put(self.url, json=dict(self.form, model=[self.form["api_key"]]))
        self.assertEqual(invalid.status_code, 400)
        self.assertNotIn(self.form["api_key"], invalid.text)

    def test_block_nonlocal_and_untrusted_origin(self):
        for headers in ({"origin": "https://other.invalid"}, {"x-firet-settings": ""}):
            self.assertEqual(self.client.post(self.url + "/list", json=self.form, headers=headers).status_code, 403)
        with TestClient(self.client.app, client=("192.0.2.10", 2000)) as remote:
            self.assertEqual(remote.get(self.url).status_code, 403)
        self.assertFalse(self.path.exists())

    def test_disable_removes_saved_key_and_prevents_environment_fallback(self):
        with patch.dict(os.environ, LLM_PROVIDER="openai", LLM_API_KEY="legacy-key",
                        LLM_BASE_URL=self.form["base_url"], LLM_MODEL="legacy"):
            self.assertEqual(NewsAPI().reader, "legacy")
            self.client.put(self.url, json=self.form)
            self.assertFalse(self.client.delete(self.url).json()["configured"])
            self.assertEqual(config.load_config().api_key, "")
            with self.assertRaises(ModelUnavailable):
                NewsAPI()
