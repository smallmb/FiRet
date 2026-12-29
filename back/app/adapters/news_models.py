"""从 FastAPI 和评估脚本按需调用服务端 Vercel AI SDK。"""
import json
import os
from pathlib import Path
import subprocess

import httpx
import numpy as np

from .news_model_config import ModelConfig, ModelUnavailable, load_config

_SCRIPT = Path(__file__).with_name("news_ai") / "index.mjs"


def list_models(config: ModelConfig) -> list[str]:
    """兼容适配器未提供模型目录，使用项目现有 HTTP 客户端读取标准目录。"""
    try:
        response = httpx.get(
            config.base_url + "/models", headers={"Authorization": f"Bearer {config.api_key}"},
            timeout=12, follow_redirects=False, trust_env=False,
        )
        if response.status_code in (401, 403):
            raise ModelUnavailable("读取模型列表时鉴权失败，请检查 API Key。")
        response.raise_for_status()
        rows = response.json()["data"]
        if not isinstance(rows, list):
            raise ValueError
        # 只返回模型标识，不透传服务商元数据、响应头或错误信息。
        models = {row["id"].strip() for row in rows if isinstance(row, dict)
                  and isinstance(row.get("id"), str) and 0 < len(row["id"]) <= 512
                  and config.api_key not in row["id"] and row["id"].isprintable()}
        return sorted(models - {""}, key=str.casefold)
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, TypeError):
        raise ModelUnavailable("无法读取模型列表，请检查 API 地址，或手动输入模型名。") from None


class NewsAPI:
    """只读取后端配置，禁用时不启动 Node，也不向默认地址发送新闻。"""

    def __init__(self, config: ModelConfig | None = None):
        config = config or load_config()
        if not config.configured:
            raise ModelUnavailable("请在设置中的「模型配置」填写 API 地址、密钥和聊天模型。")
        config.validate()
        self.reader = config.model
        self.encoder = config.embedding_model
        self._base = config.base_url
        self._key = config.api_key

    def _invoke(self, payload, timeout):
        """模型调用完成后子进程退出，不额外启动常驻服务或开放监听端口。"""
        env = {key: os.environ[key] for key in ("PATH", "SYSTEMROOT", "TEMP", "TMP", "NODE_EXTRA_CA_CERTS")
               if key in os.environ}
        env.update(LLM_BASE_URL=self._base, LLM_API_KEY=self._key,
                   LLM_MODEL=self.reader, LLM_EMBEDDING_MODEL=self.encoder)
        try:
            process = subprocess.run(
                ["node", str(_SCRIPT)], input=json.dumps(payload, ensure_ascii=False).encode(),
                env=env, capture_output=True, check=True, timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            response = json.loads(process.stdout)
        except subprocess.TimeoutExpired as exc:
            raise ModelUnavailable("模型 API 请求超时，请稍后重试。") from exc
        except (OSError, subprocess.CalledProcessError, ValueError) as exc:
            raise ModelUnavailable("无法调用 AI SDK，请检查后端 Node.js 和依赖。") from exc
        if "result" in response:
            return response["result"]
        if response.get("status") in (401, 403):
            raise ModelUnavailable("模型 API 鉴权失败，请检查 API Key 和模型权限。")
        if response.get("status") == 429:
            raise ModelUnavailable("模型 API 已限流或额度不足，请稍后重试。")
        raise ModelUnavailable("模型 API 暂不可用或返回格式无效，请检查服务和模型配置。")

    def interpret(self, prompt, labels):
        """只提交业务模块构造的有限证据。"""
        return self._invoke(dict(prompt=prompt, labels=labels), timeout=50)

    def extract_event(self, prompt, schema):
        """使用同一服务商及模型抽取结构化事件，业务字段由调用方定义和核验。"""
        return self._invoke(dict(prompt=prompt, schema=schema), timeout=50)

    def test_connection(self):
        """用合成内容检查真实的结构化解读与可选向量权限，不发送用户新闻。"""
        self.interpret(
            "连接测试。请返回 label 为中性，quote 为连接测试，reason 为测试成功的 JSON。",
            ["正面", "中性", "负面", "待核实"],
        )
        if self.encoder:
            try:
                self.encode(["连接测试"])
            except ModelUnavailable:
                raise ModelUnavailable("聊天模型连接成功，向量模型调用失败，请检查模型名和权限。") from None

    def encode(self, texts):
        """校验向量数量、维度和数值，统一归一化后再计算相似度。"""
        if not self.encoder:
            raise ModelUnavailable("未配置向量模型。")
        result = self._invoke(dict(texts=[text[:380] for text in texts]), timeout=20)
        try:
            values = np.asarray(result, dtype=np.float32)
            if values.ndim != 2 or len(values) != len(texts):
                raise ValueError
            norms = np.linalg.norm(values, axis=1, keepdims=True)
            if not np.isfinite(norms).all() or (norms <= 0).any():
                raise ValueError
            return values / norms
        except (ValueError, TypeError) as exc:
            raise ModelUnavailable("向量 API 返回了无效数据。") from exc
