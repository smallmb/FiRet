"""可重建的批次结果，按原文和服务配置隔离，不保存凭据。"""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parents[3] / "var" / "news-reviews"


def location(stock, event, config):
    """原文、模型或业务版本改变时重新核验。"""
    parts = ["v1", stock.symbol, stock.name, event["id"], event["evidence"], event["label"],
             config.base_url, config.model]
    key = sha256(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()
    return ROOT / key[:2] / (key + ".json")


def read(path, cutoff):
    """历史快照不能展示未来才生成的分析。"""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if datetime.fromisoformat(data["created"]) <= cutoff and data["facts"]:
            return data
    except (OSError, KeyError, TypeError, ValueError):
        return None


def save(path, facts):
    """同目录原子替换，刷新时不会读取半条结果。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", dir=path.parent, encoding="utf-8", delete=False) as stream:
        json.dump(dict(created=datetime.now(timezone.utc).isoformat(), facts=facts), stream, ensure_ascii=False)
    Path(stream.name).replace(path)
