"""跨平台凭据加密：优先主密钥 Fernet，Windows 默认兼容 DPAPI，Linux/macOS 自动生成 0600 本机密钥。"""
from __future__ import annotations

import base64
import ctypes as ct
from ctypes import wintypes as wt
import os
from pathlib import Path
import tempfile
import threading
from typing import Any

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

FERNET_PREFIX = b"FIRET_FERNET_V1:"
LOCAL_KEY_PATH = Path(__file__).resolve().parents[2] / "var" / "secrets" / ".master.key"
_HKDF_SALT = b"firet-protected-file-v1"
_HKDF_INFO = b"fernet-key"
_LOCAL_KEY_LOCK = threading.Lock()


class Blob(ct.Structure):
    """Windows 数据块包含字节数和缓冲区指针。"""

    _fields_ = [("cbData", wt.DWORD), ("pbData", ct.POINTER(ct.c_ubyte))]


def _master_key_env() -> str:
    return os.getenv("FIRET_MASTER_KEY", "").strip()


def storage_backend_info() -> dict[str, Any]:
    """返回非敏感的凭据存储后端元信息。"""
    if _master_key_env():
        return {"mode": "master_key", "cross_platform": True}
    if os.name == "nt":
        return {"mode": "dpapi", "cross_platform": False}
    return {"mode": "local_keyfile", "cross_platform": True}


def _derive_fernet(secret: bytes) -> Fernet:
    derived = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=_HKDF_SALT,
        info=_HKDF_INFO,
    ).derive(secret)
    return Fernet(base64.urlsafe_b64encode(derived))


def _local_key(*, create: bool) -> bytes:
    """在非 Windows 且未设置主密钥时，读取或原子生成 0600 本机密钥文件。"""
    with _LOCAL_KEY_LOCK:
        if LOCAL_KEY_PATH.exists():
            raw = LOCAL_KEY_PATH.read_bytes().strip()
            if not raw:
                raise RuntimeError("本机密钥文件为空，无法加解密凭据")
            return raw
        if not create:
            raise RuntimeError("缺少 FIRET_MASTER_KEY 或本机密钥文件，无法解密凭据")
        LOCAL_KEY_PATH.parent.mkdir(parents=True, exist_ok=True)
        generated = Fernet.generate_key()
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        try:
            fd = os.open(LOCAL_KEY_PATH, flags, 0o600)
        except FileExistsError:
            raw = LOCAL_KEY_PATH.read_bytes().strip()
            if not raw:
                raise RuntimeError("本机密钥文件为空，无法加解密凭据") from None
            return raw
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(generated)
                handle.flush()
                os.fsync(handle.fileno())
            if os.name != "nt":
                os.chmod(LOCAL_KEY_PATH, 0o600)
        except BaseException:
            LOCAL_KEY_PATH.unlink(missing_ok=True)
            raise
        return generated


def _dpapi_crypt(data: bytes, protect: bool) -> bytes:
    """使用与原扶摇凭据相同的用户范围和标志，兼容已保存的 Windows 文件。"""
    if os.name != "nt":
        raise RuntimeError("当前凭据为 Windows DPAPI 格式，非 Windows 环境无法解密")
    buf = ct.create_string_buffer(data)
    source = Blob(len(data), ct.cast(buf, ct.POINTER(ct.c_ubyte)))
    result = Blob()
    fn = ct.windll.crypt32.CryptProtectData if protect else ct.windll.crypt32.CryptUnprotectData
    fn.argtypes = [ct.POINTER(Blob), ct.c_void_p, ct.c_void_p, ct.c_void_p, ct.c_void_p, wt.DWORD, ct.POINTER(Blob)]
    fn.restype = wt.BOOL
    if not fn(ct.byref(source), None, None, None, None, 1, ct.byref(result)):
        raise RuntimeError("无法加解密本机凭据")
    try:
        return ct.string_at(result.pbData, result.cbData)
    finally:
        ct.windll.kernel32.LocalFree.argtypes = [ct.c_void_p]
        ct.windll.kernel32.LocalFree(ct.cast(result.pbData, ct.c_void_p))


def crypt(data: bytes, protect: bool) -> bytes:
    """加解密本机凭据，自动识别 Fernet AEAD 与历史 Windows DPAPI 格式。"""
    master = _master_key_env()
    if protect:
        if master:
            return FERNET_PREFIX + _derive_fernet(master.encode("utf-8")).encrypt(data)
        if os.name == "nt":
            return _dpapi_crypt(data, True)
        return FERNET_PREFIX + _derive_fernet(_local_key(create=True)).encrypt(data)

    if data.startswith(FERNET_PREFIX):
        token = data[len(FERNET_PREFIX):]
        secret = master.encode("utf-8") if master else _local_key(create=False)
        try:
            return _derive_fernet(secret).decrypt(token)
        except InvalidToken:
            raise RuntimeError("无法解密本机凭据，请检查主密钥配置") from None

    return _dpapi_crypt(data, False)


def write_protected(path: Path, data: bytes) -> None:
    """临时文件中也只写密文，保存失败时保留原配置。"""
    encrypted = crypt(data, True)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as file:
            file.write(encrypted)
            file.flush()
            os.fsync(file.fileno())
        if os.name != "nt":
            os.chmod(temp, 0o600)
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)
