"""
memory.py - the "brain" of the assistant.

Everything is stored in a local SQLite database (chat_history.db), so chats
survive app restarts, browser refreshes and reboots.

Two kinds of memory live here:
1. Conversation memory  - every chat and every message, saved permanently.
2. Cross-chat recall    - find relevant things you asked in OTHER chats, so the
                          assistant can answer "according to what we discussed".
"""
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent / "chat_history.db"

STOPWORDS = {
    "what", "which", "when", "where", "who", "whom", "why", "how", "this",
    "that", "these", "those", "with", "from", "have", "does", "about", "explain",
    "difference", "between", "give", "tell", "please", "could", "would",
    "should", "there", "their", "your", "into", "than", "then", "them",
    "are", "the", "and", "for", "you", "can", "is", "in", "of", "to", "a",
}


# -----------------------------------
# DB helpers
# -----------------------------------
@contextmanager
def _connect():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    try:
        yield con
        con.commit()
    finally:
        con.close()


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def init_db() -> None:
    """Create tables if they do not exist yet."""
    with _connect() as con:
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS conversations (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                title      TEXT NOT NULL,
                domain     TEXT NOT NULL DEFAULT 'General',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS messages (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id INTEGER NOT NULL
                                REFERENCES conversations(id) ON DELETE CASCADE,
                role            TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
                content         TEXT NOT NULL,
                created_at      TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_messages_conv
                ON messages(conversation_id);
            """
        )


# -----------------------------------
# Conversations
# -----------------------------------
def create_conversation(first_message: str, domain: str = "General") -> int:
    title = " ".join(first_message.split())[:60] or "New chat"
    now = _now()
    with _connect() as con:
        cur = con.execute(
            "INSERT INTO conversations (title, domain, created_at, updated_at) "
            "VALUES (?, ?, ?, ?)",
            (title, domain, now, now),
        )
        return cur.lastrowid


def get_conversation(conv_id: int):
    with _connect() as con:
        row = con.execute(
            "SELECT * FROM conversations WHERE id = ?", (conv_id,)
        ).fetchone()
        return dict(row) if row else None


def list_conversations(search: str = "") -> list[dict]:
    """All chats, newest first. If `search` is given, match title or any message."""
    search = search.strip()
    with _connect() as con:
        if not search:
            rows = con.execute(
                "SELECT * FROM conversations ORDER BY updated_at DESC, id DESC"
            ).fetchall()
        else:
            like = f"%{search}%"
            rows = con.execute(
                """
                SELECT DISTINCT c.* FROM conversations c
                LEFT JOIN messages m ON m.conversation_id = c.id
                WHERE c.title LIKE ? OR m.content LIKE ?
                ORDER BY c.updated_at DESC, c.id DESC
                """,
                (like, like),
            ).fetchall()
        return [dict(r) for r in rows]


def rename_conversation(conv_id: int, new_title: str) -> None:
    new_title = new_title.strip()
    if not new_title:
        return
    with _connect() as con:
        con.execute(
            "UPDATE conversations SET title = ? WHERE id = ?",
            (new_title[:80], conv_id),
        )


def delete_conversation(conv_id: int) -> None:
    with _connect() as con:
        con.execute("DELETE FROM conversations WHERE id = ?", (conv_id,))


def delete_all() -> None:
    with _connect() as con:
        con.execute("DELETE FROM conversations")


# -----------------------------------
# Messages
# -----------------------------------
def add_message(conv_id: int, role: str, content: str) -> None:
    now = _now()
    with _connect() as con:
        con.execute(
            "INSERT INTO messages (conversation_id, role, content, created_at) "
            "VALUES (?, ?, ?, ?)",
            (conv_id, role, content, now),
        )
        con.execute(
            "UPDATE conversations SET updated_at = ? WHERE id = ?", (now, conv_id)
        )


def get_messages(conv_id: int) -> list[dict]:
    with _connect() as con:
        rows = con.execute(
            "SELECT role, content, created_at FROM messages "
            "WHERE conversation_id = ? ORDER BY id",
            (conv_id,),
        ).fetchall()
        return [dict(r) for r in rows]


# -----------------------------------
# Cross-chat recall ("brain")
# -----------------------------------
def _keywords(text: str) -> list[str]:
    words = re.findall(r"[a-zA-Z0-9_+#.]{3,}", text.lower())
    seen, result = set(), []
    for w in words:
        w = w.strip(".")
        if w and w not in STOPWORDS and w not in seen:
            seen.add(w)
            result.append(w)
    return result[:8]


def recall_relevant(query: str, exclude_conv_id: int | None = None, limit: int = 3) -> list[dict]:
    """
    Look through OTHER chats for earlier questions related to `query`.
    Returns [{"title", "question", "answer"}, ...], best match first.
    """
    keywords = _keywords(query)
    if not keywords:
        return []

    clauses = " OR ".join(["LOWER(m.content) LIKE ?"] * len(keywords))
    params: list = [f"%{k}%" for k in keywords]

    sql = f"""
        SELECT m.id, m.conversation_id, m.content, c.title
        FROM messages m
        JOIN conversations c ON c.id = m.conversation_id
        WHERE m.role = 'user' AND ({clauses})
    """
    if exclude_conv_id is not None:
        sql += " AND m.conversation_id != ?"
        params.append(exclude_conv_id)
    sql += " ORDER BY m.id DESC LIMIT 60"

    with _connect() as con:
        candidates = con.execute(sql, params).fetchall()

        scored = []
        for row in candidates:
            text = row["content"].lower()
            score = sum(1 for k in keywords if k in text)
            scored.append((score, row["id"], row))
        scored.sort(key=lambda t: (t[0], t[1]), reverse=True)

        results = []
        for score, _, row in scored[:limit]:
            answer = con.execute(
                "SELECT content FROM messages WHERE conversation_id = ? "
                "AND role = 'assistant' AND id > ? ORDER BY id LIMIT 1",
                (row["conversation_id"], row["id"]),
            ).fetchone()
            results.append(
                {
                    "title": row["title"],
                    "question": row["content"],
                    "answer": answer["content"] if answer else "",
                }
            )
        return results
