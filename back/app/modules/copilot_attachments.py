"""校验助手收到的附件，模型只接收本次请求内的文件数据。"""
import base64
import binascii
import re
from pathlib import PurePosixPath

MAX_FILE_BYTES = 3 * 1024 * 1024
MAX_FILES = 3
TEXT_TYPES = {"text/plain", "text/markdown", "text/csv", "application/json", "text/xml", "application/xml", "application/yaml"}
FILE_TYPES = TEXT_TYPES | {"image/png", "image/jpeg", "image/webp", "application/pdf"}


class CopilotInputError(ValueError):
    """可直接展示给用户的附件或技能错误。"""


def normalize_file(part: dict) -> dict:
    """只接受内嵌数据，避免服务端读取路径或远程地址。"""
    media = str(part.get("mediaType", "")).lower()
    url = part.get("url")
    if media not in FILE_TYPES or not isinstance(url, str):
        raise CopilotInputError("附件格式不支持，请使用文本、CSV、JSON、PDF 或 PNG、JPEG、WebP。")
    prefix = f"data:{media};base64,"
    if not url.startswith(prefix) or len(url) > len(prefix) + (MAX_FILE_BYTES + 2) // 3 * 4:
        raise CopilotInputError("附件数据无效或超过 3 MB。")
    try:
        content = base64.b64decode(url[len(prefix):], validate=True)
    except (ValueError, binascii.Error):
        raise CopilotInputError("附件数据无效。") from None
    if len(content) > MAX_FILE_BYTES:
        raise CopilotInputError("单个附件不能超过 3 MB。")
    if media in TEXT_TYPES:
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            try:
                text = content.decode("gb18030")
            except UnicodeDecodeError:
                raise CopilotInputError("文本附件请使用 UTF-8 或 GB18030 编码。") from None
        if len(text) > 120000:
            raise CopilotInputError("单个文本附件不能超过 12 万字，请先拆分文件。")
        url = prefix + base64.b64encode(text.encode("utf-8")).decode("ascii")
    name = str(part.get("filename") or "附件").replace("\\", "/")
    name = re.sub(r"[\x00-\x1f\x7f]", "", PurePosixPath(name).name)[:120] or "附件"
    return {"type": "file", "mediaType": media, "filename": name, "url": url}
