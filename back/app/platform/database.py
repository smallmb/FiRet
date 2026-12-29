"""管理 PostgreSQL 连接和 SQLAlchemy 会话。"""

from __future__ import annotations

import os
from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker


class Base(DeclarativeBase):
    """所有 PostgreSQL ORM 模型的声明基类。"""


def _database_url() -> str:
    """读取数据库地址并统一使用 psycopg 3 驱动。"""
    value = os.getenv("DATABASE_URL", "").strip()
    if not value:
        raise RuntimeError("尚未配置 DATABASE_URL。")
    if value.startswith("postgresql://"):
        value = value.replace("postgresql://", "postgresql+psycopg://", 1)
    if value.startswith("postgresql+psycopg2://"):
        value = value.replace("postgresql+psycopg2://", "postgresql+psycopg://", 1)
    return value


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """按需创建 PostgreSQL 连接池，避免导入模块时连接数据库。"""
    # 限制数据库拨号时间，避免数据库离线时采集任务长期占用调度槽。
    return create_engine(
        _database_url(),
        connect_args={"connect_timeout": 5},
        pool_pre_ping=True,
        future=True,
    )


@lru_cache(maxsize=1)
def get_session_factory() -> sessionmaker:
    """复用线程安全的 SQLAlchemy 会话工厂。"""
    return sessionmaker(bind=get_engine(), expire_on_commit=False, future=True)
