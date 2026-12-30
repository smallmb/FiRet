"""本机助手会话与消息的持久化，按会话编号隔离。"""
from contextlib import closing, contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import threading

DATABASE = Path(__file__).resolve().parents[2] / "var" / "copilot.sqlite3"
_SCHEMA_LOCK = threading.Lock()
_INITIALIZED_PATHS: set[Path] = set()


def stamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def _ensure_schema(db_path: Path) -> None:
    """每个数据库路径仅初始化一次表结构并启用 WAL 模式，支持测试替换路径。"""
    resolved = db_path.resolve()
    if resolved in _INITIALIZED_PATHS and resolved.exists():
        return
    with _SCHEMA_LOCK:
        if resolved in _INITIALIZED_PATHS and resolved.exists():
            return
        resolved.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(resolved, timeout=15)) as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.execute("PRAGMA synchronous = NORMAL")
            db.execute("PRAGMA foreign_keys = ON")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS threads (
                    id TEXT PRIMARY KEY, title TEXT, archived INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL, updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS messages (
                    thread_id TEXT NOT NULL REFERENCES threads(id) ON DELETE CASCADE,
                    id TEXT NOT NULL, position INTEGER NOT NULL, payload TEXT NOT NULL,
                    PRIMARY KEY (thread_id, id)
                );
            """)
        _INITIALIZED_PATHS.add(resolved)


@contextmanager
def connect():
    """每次操作独立连接，删除会话时级联删除消息。"""
    db_path = Path(DATABASE)
    _ensure_schema(db_path)
    with closing(sqlite3.connect(db_path, timeout=15)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("PRAGMA synchronous = NORMAL")
        db.execute("PRAGMA busy_timeout = 15000")
        with db:
            yield db


def list_threads() -> list[dict]:
    """按最近活动时间返回会话，包含归档状态。"""
    with connect() as db:
        return [dict(row) for row in db.execute(
            "SELECT * FROM threads ORDER BY updated_at DESC, id DESC")]


def get_thread(thread_id: str) -> dict | None:
    with connect() as db:
        row = db.execute("SELECT * FROM threads WHERE id = ?", (thread_id,)).fetchone()
        if not row:
            return None
        messages = [json.loads(item["payload"]) for item in db.execute(
            "SELECT payload FROM messages WHERE thread_id = ? ORDER BY position", (thread_id,))]
        return {**dict(row), "messages": messages}


def begin_thread(thread_id: str) -> bool:
    """首次发送时创建会话，返回是否为新会话。"""
    now = stamp()
    with connect() as db:
        result = db.execute(
            "INSERT OR IGNORE INTO threads(id, created_at, updated_at) VALUES (?, ?, ?)",
            (thread_id, now, now))
        return result.rowcount == 1


def save_message(thread_id: str, message: dict) -> None:
    """保存文本消息，重复发送时按消息编号更新。"""
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("SELECT 1 FROM threads WHERE id = ?", (thread_id,)).fetchone():
            return
        position = db.execute(
            "SELECT COALESCE(MAX(position), -1) + 1 FROM messages WHERE thread_id = ?",
            (thread_id,)).fetchone()[0]
        db.execute("""
            INSERT INTO messages(thread_id, id, position, payload) VALUES (?, ?, ?, ?)
            ON CONFLICT(thread_id, id) DO UPDATE SET payload = excluded.payload
        """, (thread_id, message["id"], position, json.dumps(message, ensure_ascii=False)))
        db.execute("UPDATE threads SET updated_at = ? WHERE id = ?", (stamp(), thread_id))


def set_title(thread_id: str, title: str) -> None:
    """只为尚未命名的会话写入自动标题。"""
    with connect() as db:
        db.execute("UPDATE threads SET title = ? WHERE id = ? AND title IS NULL", (title, thread_id))


def set_archived(thread_id: str, archived: bool) -> bool:
    with connect() as db:
        return db.execute("UPDATE threads SET archived = ?, updated_at = ? WHERE id = ?",
                          (int(archived), stamp(), thread_id)).rowcount == 1


def delete_thread(thread_id: str) -> bool:
    with connect() as db:
        return db.execute("DELETE FROM threads WHERE id = ?", (thread_id,)).rowcount == 1


def delete_message(thread_id: str, message_id: str) -> bool:
    """删除指定会话中的一条消息。"""
    with connect() as db:
        deleted = db.execute("DELETE FROM messages WHERE thread_id = ? AND id = ?",
                             (thread_id, message_id)).rowcount == 1
        if deleted:
            db.execute("UPDATE threads SET updated_at = ? WHERE id = ?", (stamp(), thread_id))
        return deleted


def delete_after(thread_id: str, message_id: str) -> None:
    """重新生成时移除选定用户消息之后的旧回复和后续分支。"""
    with connect() as db:
        db.execute("""DELETE FROM messages WHERE thread_id = ? AND position >
                      (SELECT position FROM messages WHERE thread_id = ? AND id = ?)""",
                   (thread_id, thread_id, message_id))
