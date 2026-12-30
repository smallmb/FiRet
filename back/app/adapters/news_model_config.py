"""新闻模型连接配置。设置页优先于旧环境变量，每次调用前重新读取。"""
from dataclasses import asdict, dataclass, field
import ipaddress
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from app.platform.protected_file import crypt, write_protected

PATH = Path(__file__).resolve().parents[2] / "var" / "secrets" / "news-model.dpapi"


def _allow_local_llm() -> bool:
    return os.getenv("FIRET_ALLOW_LOCAL_LLM", "").strip() == "1"


def _is_blocked_ip(host: str, *, allow_local: bool) -> bool:
    try:
        ip = ipaddress.ip_address(host.split("%", 1)[0])
    except ValueError:
        return False
    target = getattr(ip, "ipv4_mapped", None) or ip
    if target.is_link_local or target.is_multicast or target.is_unspecified:
        return True
    if allow_local:
        return False
    return target.is_loopback or target.is_private or target.is_reserved or not target.is_global


class ModelUnavailable(Exception):
    """错误内容可以直接展示，不包含任何密钥或服务商响应。"""


@dataclass(frozen=True)
class ModelConfig:
    base_url: str = ""
    api_key: str = field(default="", repr=False)
    model: str = ""
    embedding_model: str = ""

    @property
    def configured(self):
        """只有必要参数齐全时才能直接发起解读。"""
        return bool(self.base_url and self.api_key and self.model)

    def public(self):
        """不要将解密后的密钥传回浏览器。"""
        return dict(base_url=self.base_url, model=self.model, embedding_model=self.embedding_model,
                    configured=self.configured)

    def validate(self, *, require_model=True):
        """查询模型列表只需要基址与密钥，实际解读还需要模型名。"""
        allow_local = _allow_local_llm()
        schemes = ("http", "https") if allow_local else ("https",)
        try:
            url = urlsplit(self.base_url)
            port = url.port
            host = (url.hostname or "").rstrip(".").lower()
            if (url.scheme not in schemes or not host or url.username is not None or url.password is not None
                    or url.query or url.fragment or "\\" in self.base_url
                    or any(c.isspace() or ord(c) < 32 for c in self.base_url)
                    or host in {"0.0.0.0", "::", "metadata.google.internal"}
                    or (not allow_local and (
                        port == 11434
                        or host in {"localhost", "127.0.0.1", "::1"}
                        or host.endswith(".localhost")
                    ))
                    or _is_blocked_ip(host, allow_local=allow_local)):
                raise ValueError
        except ValueError:
            raise ModelUnavailable("请填写远程 HTTPS 基址，保留版本路径，不要附带密钥或查询参数。") from None
        if not self.api_key or any(not 33 <= ord(c) <= 126 for c in self.api_key):
            raise ModelUnavailable("请填写有效的 API Key。")
        if require_model and not self.model:
            raise ModelUnavailable("请选择或输入聊天模型。")


def load_config() -> ModelConfig:
    """首次保存前兼容环境配置，显式停用后不重新启用旧密钥。"""
    try:
        if PATH.exists():
            return ModelConfig(**json.loads(crypt(PATH.read_bytes(), False)))
    except (OSError, RuntimeError, ValueError, TypeError):
        raise ModelUnavailable("本机模型配置无法解密，请重新填写并保存。") from None
    if os.getenv("LLM_PROVIDER", "").strip().lower() not in {"openai", "openai-compatible"}:
        return ModelConfig()
    return ModelConfig(os.getenv("LLM_BASE_URL", "").strip().rstrip("/"), os.getenv("LLM_API_KEY", "").strip(),
                       os.getenv("LLM_MODEL", "").strip(), os.getenv("LLM_EMBEDDING_MODEL", "").strip())


def resolve_config(body, *, require_model=True) -> ModelConfig:
    """输入空密钥表示沿用凭据，基址变更时强制重新输入。"""
    if not isinstance(body, dict):
        raise ModelUnavailable("模型配置格式无效。")
    fields = {}
    for name, limit in (("base_url", 2048), ("api_key", 4096), ("model", 512), ("embedding_model", 512)):
        value = body.get(name, "")
        if not isinstance(value, str) or len(value) > limit or "\0" in value:
            raise ModelUnavailable("请检查模型配置的字段格式和长度。")
        fields[name] = value.strip()
    fields["base_url"] = fields["base_url"].rstrip("/")
    if not fields["api_key"]:
        saved = load_config()
        if fields["base_url"] != saved.base_url:
            raise ModelUnavailable("服务地址已变更，请重新填写 API Key。")
        fields["api_key"] = saved.api_key
    config = ModelConfig(**fields)
    config.validate(require_model=require_model)
    return config


def save_config(config: ModelConfig) -> None:
    """将服务地址、模型和凭据整体加密，避免不同版本的配置混用。"""
    try:
        write_protected(PATH, json.dumps(asdict(config)).encode())
    except (RuntimeError, OSError):
        raise ModelUnavailable("本机模型配置保存失败，请检查 Windows 用户权限。") from None
