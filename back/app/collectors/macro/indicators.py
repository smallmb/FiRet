"""兼容旧采集器导入路径，并在入口处桥接 AKShare 宏观标准化。"""

from app.adapters.akshare.macro import normalize_macro
from app.modules.macro.indicators import (
    DERIVED_SPECS,
    DISPLAY_META,
    INDICATORS_BY_TASK,
    SPECS,
)


def normalize(task, rows):
    """保留旧采集器的标准化函数签名，具体来源解析由 AKShare 适配器负责。"""
    return normalize_macro(task, rows, INDICATORS_BY_TASK[task])
