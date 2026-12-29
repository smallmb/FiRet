"""本机自动核验计划。计划与消耗分开保存，更换证券或重启不会刷新当天额度。"""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

from pydantic import BaseModel, Field, field_validator
import re

DIRECTORY = Path(__file__).resolve().parents[3] / "var" / "news-reviews"
PLAN = DIRECTORY / "schedule.json"
USAGE = DIRECTORY / "usage.json"


class Schedule(BaseModel):
    enabled: bool = False
    symbols: list[str] = Field(default_factory=list, max_length=30)
    daily: int = Field(default=10, ge=1, le=200)
    batch: int = Field(default=3, ge=1, le=3)

    @field_validator("symbols")
    @classmethod
    def check_symbols(cls, values):
        """拒绝任意字符串和重复证券。"""
        if any(not re.fullmatch(r"[A-Z]{2,8}:[A-Z0-9.-]{1,16}", v) for v in values):
            raise ValueError("证券代码格式无效")
        return list(dict.fromkeys(values))


class Usage(BaseModel):
    day: str
    calls: int = 0
    valid: int = 0
    total: int = 0
    cursor: int = 0
    status: str = "尚未执行"


def persist(path, data):
    """同目录原子写入，避免计划和计数文件写到一半被读取。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", encoding="utf8", dir=path.parent, delete=False) as f:
        f.write(data.model_dump_json())
    Path(f.name).replace(path)


def plan():
    return Schedule.model_validate_json(PLAN.read_bytes()) if PLAN.exists() else Schedule()


def usage():
    day = datetime.now(timezone(timedelta(hours=8))).date().isoformat()
    if USAGE.exists():
        saved = Usage.model_validate_json(USAGE.read_bytes())
        if saved.day == day:
            return saved
    return Usage(day=day)
