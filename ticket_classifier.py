"""Ticket Classifier (rule-based).

Maps a free-text issue description to a category, priority, and a short
troubleshooting suggestion.  No ML required — pure keyword/phrase matching.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from it_helpdesk import config

logger = config.logger


@dataclass
class ClassificationResult:
    category: str
    priority: str          # Low | Medium | High
    suggestion: str
    matched_keywords: list[str]


# ---------------------------------------------------------------------------
# Rule table
# Each rule: (category, priority, suggestion, [keywords/phrases])
# Rules are evaluated in order; first full match wins.
# ---------------------------------------------------------------------------

_RULES: list[tuple[str, str, str, list[str]]] = [
    (
        "Network",
        "High",
        (
            "Check physical cable/Wi-Fi connection. Restart the network adapter "
            "(Device Manager > right-click > Disable/Enable). Run `ipconfig /release` "
            "then `ipconfig /renew`. If on Wi-Fi, forget and re-join the network."
        ),
        [
            "wi-fi", "wifi", "wireless", "no internet", "can't connect",
            "network", "vpn", "ethernet", "ip address", "dns", "ping",
            "disconnecting", "drops connection", "slow internet", "bandwidth",
            "firewall", "proxy", "packet loss",
        ],
    ),
    (
        "Hardware",
        "High",
        (
            "Identify the failing component. Check Device Manager for yellow warning "
            "icons. Run Windows Memory Diagnostic for RAM issues. For storage, run "
            "`chkdsk C: /f`. If overheating, clean vents and check fan operation."
        ),
        [
            "hardware", "keyboard", "mouse", "monitor", "screen", "display",
            "printer", "usb", "blue screen", "bsod", "crash", "freeze", "frozen",
            "beeping", "won't turn on", "power", "battery", "fan", "overheat",
            "hard drive", "ssd", "ram", "memory", "headset", "webcam",
        ],
    ),
    (
        "Software",
        "Medium",
        (
            "Try closing and reopening the application. If it crashes, check the "
            "Windows Event Viewer (Application log) for error codes. Repair or "
            "reinstall the software via Settings > Apps. Ensure it is up to date."
        ),
        [
            "software", "application", "app", "program", "install", "uninstall",
            "update", "upgrade", "crash", "error", "not working", "won't open",
            "slow", "hang", "freeze", "license", "activation", "office", "excel",
            "word", "outlook", "browser", "chrome", "edge", "firefox",
        ],
    ),
    (
        "Access / Permissions",
        "High",
        (
            "Verify the user has the correct group membership in Active Directory. "
            "Check share permissions vs. NTFS permissions on the resource. "
            "Have the user sign out and sign back in to pick up new group policies."
        ),
        [
            "access", "permission", "denied", "forbidden", "can't open", "locked out",
            "share", "folder", "file", "drive", "mapped drive", "network drive",
            "read only", "unauthorized", "privilege", "admin rights",
        ],
    ),
    (
        "Account",
        "High",
        (
            "If the account is locked, unlock via Active Directory Users & Computers "
            "or the IT portal. For forgotten passwords, use the self-service reset "
            "tool. Verify the account has not been disabled or expired."
        ),
        [
            "account", "password", "login", "log in", "sign in", "locked",
            "expired", "forgotten", "reset", "mfa", "two-factor", "authenticator",
            "sso", "single sign-on", "credentials", "username",
        ],
    ),
]

_OTHER_RULE = (
    "Other",
    "Low",
    (
        "Please provide more detail about the issue so it can be routed correctly. "
        "Include any error messages, when the problem started, and what you were "
        "doing at the time."
    ),
    [],
)


def _kw_match(keyword: str, text: str) -> bool:
    """Return True if keyword appears as a whole word/phrase in text."""
    pattern = r"(?<!\w)" + re.escape(keyword) + r"(?!\w)"
    return bool(re.search(pattern, text))


def classify(description: str) -> ClassificationResult:
    """Classify a ticket description and return category + priority + suggestion."""
    if not description.strip():
        raise ValueError("Ticket description cannot be empty.")

    lower = description.lower()
    tokens = set(re.findall(r"[\w'-]+", lower))

    best_rule = _OTHER_RULE
    best_hits: list[str] = []

    for category, priority, suggestion, keywords in _RULES:
        hits = [kw for kw in keywords if _kw_match(kw, lower)]
        if hits and len(hits) > len(best_hits):
            best_hits = hits
            best_rule = (category, priority, suggestion, keywords)

    category, priority, suggestion, _ = best_rule
    logger.info(
        "Ticket classified: category=%s priority=%s keywords=%s",
        category,
        priority,
        best_hits,
    )
    return ClassificationResult(
        category=category,
        priority=priority,
        suggestion=suggestion,
        matched_keywords=best_hits,
    )
