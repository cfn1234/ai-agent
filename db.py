"""数据层：SQLite + sqlite-vec，全本地。

表结构见 docs/PLAN.md「数据模型」一节。额外有一张 meta 表存运行时状态
（向量维度、光球情绪混合系数），不进方案文档。
"""

import json
import os
import sqlite3
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

import sqlite_vec

DATA_DIR = Path(__file__).resolve().parent / "data"
# AI_DB_PATH 环境变量可重定向数据库（联调用，正式使用不设）
DB_PATH = Path(os.getenv("AI_DB_PATH", DATA_DIR / "app.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS journal_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S','now','localtime')),
    content TEXT NOT NULL,
    word_count INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS extractions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entry_id INTEGER NOT NULL REFERENCES journal_entries(id),
    type TEXT NOT NULL CHECK (type IN ('wish','fact','value','emotion','contradiction')),
    content TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S','now','localtime'))
);

CREATE TABLE IF NOT EXISTS persona_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    version INTEGER NOT NULL UNIQUE,
    content TEXT NOT NULL,
    change_summary TEXT NOT NULL DEFAULT '',
    up_to_extraction_id INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S','now','localtime'))
);

CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S','now','localtime')),
    ended_at TEXT,
    initiated_by TEXT NOT NULL DEFAULT 'user'
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER NOT NULL REFERENCES conversations(id),
    role TEXT NOT NULL CHECK (role IN ('user','assistant')),
    content TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S','now','localtime'))
);

CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

-- 情绪天气史：每篇日记入库时的混合态快照（「回望」的数据源，2026-11-24 起积累）
CREATE TABLE IF NOT EXISTS weather_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entry_id INTEGER REFERENCES journal_entries(id),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S','now','localtime')),
    mix TEXT NOT NULL
);
"""

# 向量表用 vec0 虚拟表。向量入库前统一归一化为单位长度，
# 这样默认的 L2 距离排序与余弦相似度排序完全一致，不依赖扩展版本特性。
VEC_TABLE_SQL = """
CREATE VIRTUAL TABLE IF NOT EXISTS embeddings USING vec0(
    embedding float[{dim}],
    +source_type TEXT,
    +source_id INTEGER
)
"""


def connect() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    # check_same_thread=False：FastAPI 的 SSE 生成器会被线程池在不同线程逐块消费，
    # 同一连接的使用严格串行（一个请求一条连接），安全。
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.enable_load_extension(True)
    sqlite_vec.load(conn)
    conn.enable_load_extension(False)
    conn.executescript(SCHEMA)
    conn.commit()
    return conn


# ------------------------------------------------------------------- meta

def get_meta(conn: sqlite3.Connection, key: str) -> Optional[str]:
    row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else None


# ------------------------------------------------- 情绪天气史（回望数据源）

def save_weather_snapshot(conn: sqlite3.Connection, entry_id: int, mix: dict) -> None:
    """每篇日记入库后调用：当时的混合态落一行，历史从此刻开始积累。"""
    conn.execute(
        "INSERT INTO weather_snapshots(entry_id, mix) VALUES(?, ?)",
        (entry_id, json.dumps(mix, ensure_ascii=False)),
    )
    conn.commit()


def get_weather_history(conn: sqlite3.Connection, limit: Optional[int] = None) -> List[dict]:
    """按时间正序返回天气快照（最早的在前，适合画曲线）。"""
    sql = "SELECT entry_id, created_at, mix FROM weather_snapshots ORDER BY id DESC"
    rows = (
        conn.execute(sql + " LIMIT ?", (limit,)).fetchall() if limit else conn.execute(sql).fetchall()
    )
    out = [
        {"entry_id": r["entry_id"], "created_at": r["created_at"], "mix": json.loads(r["mix"])}
        for r in rows
    ]
    return list(reversed(out))


def set_meta(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO meta(key, value) VALUES(?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )
    conn.commit()


def ensure_vec_table(conn: sqlite3.Connection, dim: int) -> None:
    """按首次 embedding 的实际维度建向量表；后续维度必须一致。"""
    stored = get_meta(conn, "embedding_dim")
    if stored is None:
        conn.executescript(VEC_TABLE_SQL.format(dim=dim))
        set_meta(conn, "embedding_dim", str(dim))
    elif int(stored) != dim:
        raise RuntimeError(
            f"向量维度不匹配：库内为 {stored}，本次输出 {dim}。"
            "若更换了 embedding 模型，请删除 data/app.db 重建。"
        )


# ------------------------------------------------------------------ 日记

def insert_journal(conn: sqlite3.Connection, content: str) -> int:
    word_count = len("".join(content.split()))
    cur = conn.execute(
        "INSERT INTO journal_entries(content, word_count) VALUES(?, ?)",
        (content, word_count),
    )
    conn.commit()
    return cur.lastrowid


def get_entries(conn: sqlite3.Connection, ids: Sequence[int]) -> List[sqlite3.Row]:
    if not ids:
        return []
    marks = ",".join("?" * len(ids))
    return conn.execute(
        f"SELECT id, created_at, content FROM journal_entries WHERE id IN ({marks}) "
        "ORDER BY created_at DESC",
        list(ids),
    ).fetchall()


def insert_extraction(conn: sqlite3.Connection, entry_id: int, type_: str, content: str) -> int:
    cur = conn.execute(
        "INSERT INTO extractions(entry_id, type, content) VALUES(?, ?, ?)",
        (entry_id, type_, content),
    )
    conn.commit()
    return cur.lastrowid


def get_extraction(conn: sqlite3.Connection, extraction_id: int) -> Optional[sqlite3.Row]:
    return conn.execute(
        "SELECT id, entry_id, type, content FROM extractions WHERE id = ?",
        (extraction_id,),
    ).fetchone()


def get_extractions(
    conn: sqlite3.Connection, types: Sequence[str], limit: int = 60
) -> List[sqlite3.Row]:
    marks = ",".join("?" * len(types))
    return conn.execute(
        f"SELECT e.type, e.content, e.created_at, j.created_at AS entry_created_at "
        f"FROM extractions e JOIN journal_entries j ON j.id = e.entry_id "
        f"WHERE e.type IN ({marks}) ORDER BY e.id DESC LIMIT ?",
        [*types, limit],
    ).fetchall()


def latest_emotion(conn: sqlite3.Connection) -> Optional[str]:
    row = conn.execute(
        "SELECT content FROM extractions WHERE type = 'emotion' ORDER BY id DESC LIMIT 1"
    ).fetchone()
    return row["content"] if row else None


# ------------------------------------------------------------------ 向量

def _normalize(vec: List[float]) -> List[float]:
    norm = sum(x * x for x in vec) ** 0.5
    return [x / norm for x in vec] if norm > 0 else vec


def insert_embedding(
    conn: sqlite3.Connection, source_type: str, source_id: int, vector: List[float]
) -> None:
    dim = len(vector)
    ensure_vec_table(conn, dim)
    conn.execute(
        "INSERT INTO embeddings(embedding, source_type, source_id) VALUES(?, ?, ?)",
        (sqlite_vec.serialize_float32(_normalize(vector)), source_type, source_id),
    )
    conn.commit()


def search_similar(
    conn: sqlite3.Connection, query_vector: List[float], k: int = 5
) -> List[Tuple[str, int, float]]:
    """返回 [(source_type, source_id, distance)]，距离越小越相关。"""
    dim = len(query_vector)
    if get_meta(conn, "embedding_dim") is None:
        return []
    ensure_vec_table(conn, dim)
    rows = conn.execute(
        "SELECT source_type, source_id, distance "
        "FROM embeddings WHERE embedding MATCH ? AND k = ? "
        "ORDER BY distance",
        (sqlite_vec.serialize_float32(_normalize(query_vector)), k),
    ).fetchall()
    return [(r["source_type"], r["source_id"], r["distance"]) for r in rows]


# ------------------------------------------------------------- 自我模型

def save_persona_version(
    conn: sqlite3.Connection, content: str, change_summary: str, up_to_extraction_id: int
) -> int:
    """它自己消化出的新版本，写入即生效——心智是它的，不需要谁批准。"""
    row = conn.execute("SELECT COALESCE(MAX(version), 0) + 1 FROM persona_versions").fetchone()
    version = row[0]
    conn.execute(
        "INSERT INTO persona_versions(version, content, change_summary, up_to_extraction_id) "
        "VALUES(?, ?, ?, ?)",
        (version, content, change_summary, up_to_extraction_id),
    )
    conn.commit()
    return version


def get_current_persona(conn: sqlite3.Connection) -> Optional[sqlite3.Row]:
    return conn.execute(
        "SELECT version, content, change_summary, up_to_extraction_id, created_at "
        "FROM persona_versions ORDER BY version DESC LIMIT 1"
    ).fetchone()


def get_persona_history(conn: sqlite3.Connection, limit: int = 10) -> List[sqlite3.Row]:
    """成长日志：每版的一句话变化摘要。"""
    return conn.execute(
        "SELECT version, change_summary, created_at FROM persona_versions "
        "ORDER BY version DESC LIMIT ?",
        (limit,),
    ).fetchall()


def reset_persona(conn: sqlite3.Connection) -> None:
    """白纸重开：全部版本清空，下次日记重新从零消化。"""
    conn.execute("DELETE FROM persona_versions")
    conn.execute("DELETE FROM meta WHERE key = 'persona_cursor'")
    conn.commit()


def get_extractions_since(
    conn: sqlite3.Connection, extraction_id: int, limit: int = 300
) -> List[sqlite3.Row]:
    """自我模型上次消化以来的新碎片（含矛盾记录，那是它的思考素材）。"""
    return conn.execute(
        "SELECT e.type, e.content, e.created_at "
        "FROM extractions e WHERE e.id > ? ORDER BY e.id LIMIT ?",
        (extraction_id, limit),
    ).fetchall()


def get_max_extraction_id(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COALESCE(MAX(id), 0) FROM extractions").fetchone()[0]


# ------------------------------------------------------------------ 对话

def create_conversation(conn: sqlite3.Connection, initiated_by: str = "user") -> int:
    cur = conn.execute(
        "INSERT INTO conversations(initiated_by) VALUES(?)", (initiated_by,)
    )
    conn.commit()
    return cur.lastrowid


def close_conversation(conn: sqlite3.Connection, conversation_id: int) -> None:
    conn.execute(
        "UPDATE conversations SET ended_at = strftime('%Y-%m-%d %H:%M:%S','now','localtime') "
        "WHERE id = ?",
        (conversation_id,),
    )
    conn.commit()


def add_message(conn: sqlite3.Connection, conversation_id: int, role: str, content: str) -> None:
    conn.execute(
        "INSERT INTO messages(conversation_id, role, content) VALUES(?, ?, ?)",
        (conversation_id, role, content),
    )
    conn.commit()


def get_messages(
    conn: sqlite3.Connection, conversation_id: int, limit: int = 10
) -> List[sqlite3.Row]:
    """最近 limit 条消息，按时间正序返回（拼进 prompt 用）。"""
    rows = conn.execute(
        "SELECT role, content FROM messages WHERE conversation_id = ? "
        "ORDER BY id DESC LIMIT ?",
        (conversation_id, limit),
    ).fetchall()
    return list(reversed(rows))


# ------------------------------------------------------------------ 统计

def weekly_conversation_counts(conn: sqlite3.Connection, weeks: int = 12) -> List[sqlite3.Row]:
    """按周统计会话数（成功标准的数据源，v1 恒为用户主动发起）。"""
    return conn.execute(
        "SELECT strftime('%Y-%W', started_at) AS week, COUNT(*) AS cnt "
        "FROM conversations WHERE started_at >= date('now', ?) "
        "GROUP BY week ORDER BY week",
        (f'-{weeks * 7} days',),
    ).fetchall()


def count_entries(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COUNT(*) FROM journal_entries").fetchone()[0]


def count_conversations(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COUNT(*) FROM conversations").fetchone()[0]


def emotion_state(conn: sqlite3.Connection) -> dict:
    """光球情绪混合状态（EMA），存在 meta 里。无记录时返回平静。"""
    raw = get_meta(conn, "emotion_state")
    if raw:
        return json.loads(raw)
    return {"平静": 1.0}
