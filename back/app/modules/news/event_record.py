"""适配 EventAlpha-LM 的事件结构，原许可见同目录 EventAlpha-LM.LICENSE。

来源为 DaVVinCi/EventAlpha-LM 的 src/eventalpha/schemas.py，版本 4c3a058b。
本项目由数据库提供证券代码，增加主体和事实状态，去掉未经校准的预测字段。
"""
from enum import Enum, IntEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class EventType(str, Enum):
    EARNINGS_BEAT = "earnings_beat"
    PROFIT_WARNING = "profit_warning"
    BUYBACK = "buyback"
    INSIDER_SELLING = "insider_selling"
    MERGER_ACQUISITION = "merger_acquisition"
    MANAGEMENT_CHANGE = "management_change"
    REGULATORY_PENALTY = "regulatory_penalty"
    LITIGATION = "litigation"
    MAJOR_CONTRACT = "major_contract"
    PRODUCT_LAUNCH = "product_launch"
    ORDER = "order"
    FINANCING = "financing"
    PARTNERSHIP = "partnership"
    CLARIFICATION = "clarification"
    OTHER = "other"


class Direction(IntEnum):
    NEGATIVE = -1
    NEUTRAL = 0
    POSITIVE = 1


class EventRecord(BaseModel):
    """供模型抽取与本地判断共同使用的事件记录。"""

    model_config = ConfigDict(extra="forbid", use_enum_values=True)

    event_type: EventType
    direction: Direction
    evidence: str = Field(min_length=4, max_length=320)

    actor: str = Field(min_length=1, max_length=80)
    role: Literal["目标公司", "子公司", "实控人", "普通股东", "交易对手", "其他", "不明确"]
    status: Literal["已确认", "预案", "否认或澄清", "传闻", "证据不足"]
    reason: str = Field(min_length=1, max_length=240)
