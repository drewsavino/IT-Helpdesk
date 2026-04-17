"""SQLite connection management and schema initialisation.

All modules that need persistence import `get_connection` from here.
The schema is created on first use — no migration tool required for MVP.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Generator

from it_helpdesk import config


def init_db(db_path: Path | None = None) -> None:
    """Create all tables if they do not already exist."""
    path = db_path or config.DB_PATH
    config.ensure_dirs()

    with get_connection(path) as conn:
        conn.executescript(_SCHEMA)


@contextmanager
def get_connection(
    db_path: Path | None = None,
) -> Generator[sqlite3.Connection, None, None]:
    """Yield a SQLite connection with row_factory set to Row."""
    path = db_path or config.DB_PATH
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Schema — extend here as new modules need tables
# ---------------------------------------------------------------------------

_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    username    TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    email       TEXT NOT NULL,
    department  TEXT NOT NULL DEFAULT '',
    status      TEXT NOT NULL DEFAULT 'active'
                    CHECK(status IN ('active', 'disabled')),
    created_at  TEXT NOT NULL          -- ISO-8601 UTC timestamp
);

CREATE TABLE IF NOT EXISTS kb_articles (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT NOT NULL,
    tags        TEXT NOT NULL DEFAULT '',   -- comma-separated
    body        TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
"""
