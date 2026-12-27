"""The idea bank's REPOSITORY: the one place that reads and writes the database.

"repo" here means the Repository pattern (not a GitHub repo). The rest of the
code asks for data with plain function calls like create_idea(...) and never
writes SQL itself. If the database ever changes, only this file changes.

Plain Python, no MCP and no AI. The MCP server calls these functions;
keeping them separate means they can be tested (and reused) on their own.

Two tables:

    ideas   id, title, notes, tags, status, created_at
    drafts  id, idea_id -> ideas.id (one draft per idea), title, body_markdown,
            word_count, updated_at

Idea status moves:  new -> drafting -> published
"""

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

# Project root = 3 folders above this file (db/ -> newsletter_studio/ -> src/ -> root).
# Using an absolute path means the database is found no matter which folder
# the client launches the server from.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "studio.db"
STYLE_GUIDE_PATH = PROJECT_ROOT / "data" / "style_guide.md"

VALID_STATUSES = ("new", "drafting", "published")

SCHEMA = """
CREATE TABLE IF NOT EXISTS ideas (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT NOT NULL,
    notes       TEXT NOT NULL DEFAULT '',
    tags        TEXT NOT NULL DEFAULT '[]',      -- JSON list, e.g. ["mcp", "security"]
    status      TEXT NOT NULL DEFAULT 'new',
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS drafts (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    idea_id        INTEGER NOT NULL UNIQUE REFERENCES ideas(id),
    title          TEXT NOT NULL,
    body_markdown  TEXT NOT NULL,
    word_count     INTEGER NOT NULL,
    updated_at     TEXT NOT NULL
);
"""


def db_path() -> Path:
    """Where the database lives. Override with STUDIO_DB_PATH (used by the demo)."""
    return Path(os.getenv("STUDIO_DB_PATH", DEFAULT_DB_PATH))


def connect() -> sqlite3.Connection:
    """Open the database, creating the file and tables on first use."""
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row  # rows behave like dicts: row["title"]
    conn.executescript(SCHEMA)
    return conn


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _idea_to_dict(row: sqlite3.Row) -> dict:
    idea = dict(row)
    idea["tags"] = json.loads(idea["tags"])
    return idea


# ── Ideas ──


def create_idea(title: str, notes: str = "", tags: list[str] | None = None) -> dict:
    title = title.strip()
    if not title:
        raise ValueError("An idea needs a title.")
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO ideas (title, notes, tags, created_at) VALUES (?, ?, ?, ?)",
            (title, notes, json.dumps(tags or []), _now()),
        )
        row = conn.execute("SELECT * FROM ideas WHERE id = ?", (cur.lastrowid,)).fetchone()
    return _idea_to_dict(row)


def list_ideas(status: str = "new", limit: int = 20) -> list[dict]:
    """List ideas with a given status, newest first. status='all' returns every idea."""
    if status != "all" and status not in VALID_STATUSES:
        raise ValueError(f"Unknown status {status!r}. Use one of: all, {', '.join(VALID_STATUSES)}.")
    limit = max(1, min(limit, 100))  # never dump the whole table into the model's context
    with connect() as conn:
        if status == "all":
            rows = conn.execute("SELECT * FROM ideas ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM ideas WHERE status = ? ORDER BY id DESC LIMIT ?", (status, limit)
            ).fetchall()
    return [_idea_to_dict(r) for r in rows]


# ── Drafts ──


def upsert_draft(idea_id: int, title: str, body_markdown: str) -> dict:
    """Create the draft for an idea, or overwrite it if one exists.

    Also moves the idea from 'new' to 'drafting'.
    """
    with connect() as conn:
        idea = conn.execute("SELECT * FROM ideas WHERE id = ?", (idea_id,)).fetchone()
        if idea is None:
            raise ValueError(f"No idea with id {idea_id}. Call list_ideas to see valid ids.")

        words = len(body_markdown.split())
        conn.execute(
            """INSERT INTO drafts (idea_id, title, body_markdown, word_count, updated_at)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(idea_id) DO UPDATE SET
                   title = excluded.title,
                   body_markdown = excluded.body_markdown,
                   word_count = excluded.word_count,
                   updated_at = excluded.updated_at""",
            (idea_id, title, body_markdown, words, _now()),
        )
        if idea["status"] == "new":
            conn.execute("UPDATE ideas SET status = 'drafting' WHERE id = ?", (idea_id,))

        draft = conn.execute(
            "SELECT id, idea_id, title, word_count, updated_at FROM drafts WHERE idea_id = ?",
            (idea_id,),
        ).fetchone()
    return dict(draft)


def get_draft(idea_id: int) -> dict | None:
    """The full draft for an idea (including the body), or None if there isn't one."""
    with connect() as conn:
        row = conn.execute("SELECT * FROM drafts WHERE idea_id = ?", (idea_id,)).fetchone()
    return dict(row) if row else None
