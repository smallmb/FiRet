"""扶摇密钥校验与本机凭据存取。"""
from pathlib import Path

from app.platform.protected_file import crypt, write_protected

PATH = Path(__file__).resolve().parents[3] / "var" / "secrets" / "fuyao.dpapi"


def validate_key(key):
    if not isinstance(key,str) or not 8<=len(key)<=512 or any(ord(c)<33 or ord(c)>126 for c in key):
        raise ValueError("invalid API key format")
    return key

def read_key():
    if not PATH.exists():return None
    return validate_key(crypt(PATH.read_bytes(),False).decode("utf-8"))

def save_key(key):
    """保留原有密钥格式，复用平台的原子写入。"""
    write_protected(PATH, validate_key(key).encode("utf-8"))


def clear_key():
    PATH.unlink(missing_ok=True)
