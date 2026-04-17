"""Knowledge Base — local SQLite-backed article store.

Articles have a title, a comma-separated tag list, and a body.
Search is keyword-in-body + keyword-in-title + tag filtering.

When a ticket is classified, the caller can call suggest() to surface
the most relevant articles automatically.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from it_helpdesk import config
from it_helpdesk.db import get_connection, init_db

logger = config.logger


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def add_article(title: str, tags: str, body: str) -> dict[str, Any]:
    """Insert a new KB article; return the saved record."""
    _validate_article(title, body)
    init_db()
    now = _utc_now()
    tags_clean = _normalise_tags(tags)

    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO kb_articles (title, tags, body, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (title.strip(), tags_clean, body.strip(), now, now),
        )
        article_id = cur.lastrowid

    logger.info("KB article added: id=%s title=%r", article_id, title)
    return get_article(article_id)


def get_article(article_id: int) -> dict[str, Any]:
    """Return a single article; raise KeyError if not found."""
    init_db()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM kb_articles WHERE id = ?", (article_id,)
        ).fetchone()
    if not row:
        raise KeyError(f"KB article not found: id={article_id}")
    return dict(row)


def list_articles() -> list[dict[str, Any]]:
    """Return all articles ordered by title."""
    init_db()
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM kb_articles ORDER BY title COLLATE NOCASE"
        ).fetchall()
    return [dict(r) for r in rows]


def search_articles(query: str, tag: str | None = None) -> list[dict[str, Any]]:
    """Search title and body by keyword, optionally filter by tag."""
    init_db()
    q = f"%{query}%"
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT * FROM kb_articles
            WHERE (title LIKE ? OR body LIKE ?)
            ORDER BY title COLLATE NOCASE
            """,
            (q, q),
        ).fetchall()

    results = [dict(r) for r in rows]

    if tag:
        tag_lower = tag.strip().lower()
        results = [
            r for r in results
            if tag_lower in [t.strip().lower() for t in r["tags"].split(",") if t.strip()]
        ]
    return results


def suggest(category: str, keywords: list[str], max_results: int = 3) -> list[dict[str, Any]]:
    """Return articles most relevant to a ticket classification.

    Matches on category name and any of the matched ticket keywords.
    Used by the ticket classifier CLI command.
    """
    init_db()
    candidates: dict[int, tuple[int, dict]] = {}

    search_terms = [category.lower()] + [kw.lower() for kw in keywords]

    with get_connection() as conn:
        for term in search_terms:
            q = f"%{term}%"
            rows = conn.execute(
                "SELECT * FROM kb_articles WHERE title LIKE ? OR body LIKE ? OR tags LIKE ?",
                (q, q, q),
            ).fetchall()
            for row in rows:
                d = dict(row)
                aid = d["id"]
                score, _ = candidates.get(aid, (0, d))
                candidates[aid] = (score + 1, d)

    ranked = sorted(candidates.values(), key=lambda x: x[0], reverse=True)
    return [article for _, article in ranked[:max_results]]


def update_article(
    article_id: int,
    title: str | None = None,
    tags: str | None = None,
    body: str | None = None,
) -> dict[str, Any]:
    """Update one or more fields of an existing article."""
    current = get_article(article_id)  # raises KeyError if missing

    new_title = title.strip() if title else current["title"]
    new_body = body.strip() if body else current["body"]
    new_tags = _normalise_tags(tags) if tags is not None else current["tags"]
    _validate_article(new_title, new_body)

    with get_connection() as conn:
        conn.execute(
            """
            UPDATE kb_articles
            SET title = ?, tags = ?, body = ?, updated_at = ?
            WHERE id = ?
            """,
            (new_title, new_tags, new_body, _utc_now(), article_id),
        )

    logger.info("KB article updated: id=%s", article_id)
    return get_article(article_id)


def delete_article(article_id: int) -> None:
    """Delete an article; raise KeyError if not found."""
    get_article(article_id)  # raises KeyError if missing
    with get_connection() as conn:
        conn.execute("DELETE FROM kb_articles WHERE id = ?", (article_id,))
    logger.info("KB article deleted: id=%s", article_id)


# ---------------------------------------------------------------------------
# Seed data — called once on first `kb list` if the table is empty
# ---------------------------------------------------------------------------

_SEED_ARTICLES = [
    (
        "Wi-Fi Disconnecting Frequently",
        "network,wifi,wireless",
        (
            "1. Check if the issue is device-specific or affects all devices.\n"
            "2. Update the wireless adapter driver via Device Manager.\n"
            "3. Change the Wi-Fi channel on the router (avoid 1, 6, 11 overlap).\n"
            "4. Disable 'Allow the computer to turn off this device to save power' "
            "   in the adapter's Power Management settings.\n"
            "5. If on 5 GHz, ensure the device is within range — 5 GHz has shorter range."
        ),
    ),
    (
        "VPN Connection Issues",
        "network,vpn,remote",
        (
            "1. Confirm your internet connection is working before starting the VPN.\n"
            "2. Check that your VPN credentials have not expired.\n"
            "3. Try an alternate VPN server/region if available.\n"
            "4. Temporarily disable the local firewall to test if it is blocking the tunnel.\n"
            "5. Reinstall the VPN client if errors persist."
        ),
    ),
    (
        "Account Locked Out",
        "account,lockout,password,active-directory",
        (
            "1. Unlock the account in Active Directory Users and Computers (ADUC).\n"
            "2. Check the badPwdCount attribute to understand how many failed attempts occurred.\n"
            "3. Review Security event logs (Event ID 4625) to find the source of failed logins.\n"
            "4. Common causes: cached credentials on a mobile device, mapped drive, or scheduled task.\n"
            "5. Advise the user to update saved passwords on all devices after unlocking."
        ),
    ),
    (
        "Outlook Crashes on Launch",
        "software,outlook,office,email",
        (
            "1. Start Outlook in safe mode: hold Ctrl while clicking the Outlook icon.\n"
            "2. If safe mode works, disable add-ins one by one (File > Options > Add-ins).\n"
            "3. Run Office repair: Settings > Apps > Microsoft Office > Modify > Quick Repair.\n"
            "4. Delete the Outlook profile and recreate it (Control Panel > Mail > Show Profiles).\n"
            "5. Check for Windows updates — some Outlook crashes are fixed by OS patches."
        ),
    ),
    (
        "Mapped Network Drive Disconnects",
        "network,drive,permissions,access",
        (
            "1. Verify the file server is online and reachable (ping the server name).\n"
            "2. Check NTFS and share permissions — the user needs at least Read on both.\n"
            "3. Re-map the drive using the UNC path: net use Z: \\\\server\\share /persistent:yes\n"
            "4. Enable 'Reconnect at sign-in' in the Map Network Drive dialog.\n"
            "5. If credentials are requested repeatedly, add them to Credential Manager."
        ),
    ),
    (
        "Blue Screen of Death (BSOD) Troubleshooting",
        "hardware,bsod,crash,bluescreen",
        (
            "1. Note the stop code shown on the blue screen (e.g., IRQL_NOT_LESS_OR_EQUAL).\n"
            "2. Check Event Viewer > Windows Logs > System for critical errors near the crash time.\n"
            "3. Run Windows Memory Diagnostic (mdsched.exe) to rule out faulty RAM.\n"
            "4. Update or roll back recently installed drivers, especially graphics and storage.\n"
            "5. Run sfc /scannow in an elevated command prompt to repair system file corruption."
        ),
    ),
    (
        "Printer Not Printing",
        "hardware,printer,print",
        (
            "1. Check the printer queue (Settings > Bluetooth & devices > Printers) for stuck jobs.\n"
            "2. Restart the Print Spooler service: services.msc > Print Spooler > Restart.\n"
            "3. Remove and re-add the printer using the correct driver from the manufacturer site.\n"
            "4. For network printers, confirm the printer IP hasn't changed (check printer display or router DHCP).\n"
            "5. Print a test page directly from the printer's control panel to isolate PC vs. printer issues."
        ),
    ),
    (
        "DNS Resolution Failing",
        "network,dns,connectivity",
        (
            "1. Run nslookup google.com to test basic DNS resolution.\n"
            "2. Check the adapter's DNS server settings (ipconfig /all).\n"
            "3. Flush the DNS cache: ipconfig /flushdns\n"
            "4. Try setting DNS manually to 8.8.8.8 and 8.8.4.4 to test if the ISP/corporate DNS is the problem.\n"
            "5. If on a corporate network, confirm the DHCP-assigned DNS servers are reachable."
        ),
    ),
]


def seed_if_empty() -> None:
    """Insert default KB articles if the table has no rows."""
    init_db()
    with get_connection() as conn:
        count = conn.execute("SELECT COUNT(*) FROM kb_articles").fetchone()[0]
    if count > 0:
        return
    for title, tags, body in _SEED_ARTICLES:
        add_article(title, tags, body)
    logger.info("KB seeded with %d default articles.", len(_SEED_ARTICLES))


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------

def _validate_article(title: str, body: str) -> None:
    if not title.strip():
        raise ValueError("Article title cannot be empty.")
    if not body.strip():
        raise ValueError("Article body cannot be empty.")


def _normalise_tags(tags: str) -> str:
    return ",".join(t.strip().lower() for t in tags.split(",") if t.strip())


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
