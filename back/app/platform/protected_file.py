"""复用 Windows 当前用户的 DPAPI，加密后再原子替换本机凭据文件。"""
import ctypes as ct
from ctypes import wintypes as wt
import os
from pathlib import Path
import tempfile


class Blob(ct.Structure):
    """Windows 数据块包含字节数和缓冲区指针。"""

    _fields_ = [("cbData", wt.DWORD), ("pbData", ct.POINTER(ct.c_ubyte))]


def crypt(data: bytes, protect: bool) -> bytes:
    """使用与原扶摇凭据相同的用户范围和标志，兼容已保存的文件。"""
    if os.name != "nt":
        raise RuntimeError("需要 Windows DPAPI")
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
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)
