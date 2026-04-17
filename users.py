"""User Account Operations (simulated).

All accounts are stored in the local SQLite database.
No real Active Directory integration — this is a training/demo simulation.
"""

from __future__ import annotations

import re
import secrets
import string
from datetime import datetime, timezone
from typing import Any

from it_helpdesk import config
from it_helpdesk.db import get_connection, init_db

logger = config.logger

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_USERNAME_RE = re.compile(r"^[a-zA-Z0-9._-]{3,32}$")

PASSWORD_LENGTH = 16
_PASSWORD_CHARS = string.ascii_letters + string.digits + "!@#$%^&*"


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def create_user(
    username: str,
    display_name: str,
    email: str,
    department: str = "",
) -> dict[str, Any]:
    """Insert a new user; raise ValueError on validation failure or duplicate."""
    _validate_username(username)
    _validate_email(email)
    init_db()

    with get_connection() as conn:
        existing = conn.execute(
            "SELECT 1 FROM users WHERE username = ?", (username,)
        ).fetchone()
        if existing:
            raise ValueError(f"Username already exists: {username}")

        now = _utc_now()
        conn.execute(
            """
            INSERT INTO users (username, display_name, email, department, status, created_at)
            VALUES (?, ?, ?, ?, 'active', ?)
            """,
            (username, display_name, email, department, now),
        )

    logger.info("User created: %s", username)
    return get_user(username)


def get_user(username: str) -> dict[str, Any]:
    """Return a single user dict; raise KeyError if not found."""
    init_db()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()
    if not row:
        raise KeyError(f"User not found: {username}")
    return dict(row)


def list_users(department: str | None = None) -> list[dict[str, Any]]:
    """Return all users, optionally filtered by department (case-insensitive)."""
    init_db()
    with get_connection() as conn:
        if department:
            rows = conn.execute(
                "SELECT * FROM users WHERE LOWER(department) = LOWER(?)",
                (department,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM users ORDER BY username"
            ).fetchall()
    return [dict(r) for r in rows]


def search_users(query: str) -> list[dict[str, Any]]:
    """Search across username, display_name, email, and department."""
    init_db()
    q = f"%{query}%"
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT * FROM users
            WHERE username LIKE ?
               OR display_name LIKE ?
               OR email LIKE ?
               OR department LIKE ?
            ORDER BY username
            """,
            (q, q, q, q),
        ).fetchall()
    return [dict(r) for r in rows]


def disable_user(username: str) -> None:
    """Set a user's status to 'disabled'; raise KeyError if not found."""
    _assert_exists(username)
    with get_connection() as conn:
        conn.execute(
            "UPDATE users SET status = 'disabled' WHERE username = ?",
            (username,),
        )
    logger.info("User disabled: %s", username)


def reset_password(username: str) -> str:
    """Generate and return a new random password (not stored — simulation only)."""
    _assert_exists(username)
    password = _generate_password()
    logger.info("Password reset for: %s", username)
    return password


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------

def _assert_exists(username: str) -> None:
    get_user(username)  # raises KeyError if missing


def _validate_username(username: str) -> None:
    if not _USERNAME_RE.match(username):
        raise ValueError(
            "Username must be 3–32 characters: letters, digits, '.', '_', '-' only."
        )


def _validate_email(email: str) -> None:
    if not _EMAIL_RE.match(email):
        raise ValueError(f"Invalid email address: {email}")


def _generate_password() -> str:
    # Guarantee at least one char from each required class
    mandatory = [
        secrets.choice(string.ascii_uppercase),
        secrets.choice(string.ascii_lowercase),
        secrets.choice(string.digits),
        secrets.choice("!@#$%^&*"),
    ]
    rest = [secrets.choice(_PASSWORD_CHARS) for _ in range(PASSWORD_LENGTH - 4)]
    pool = mandatory + rest
    secrets.SystemRandom().shuffle(pool)
    return "".join(pool)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
