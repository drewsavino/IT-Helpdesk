"""Log File Parser.

Accepts a file or directory path, filters lines by date range / severity
keyword / custom regex, and returns a structured summary.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, date
from pathlib import Path
from typing import Iterator

# Patterns that mark a line as a recognised severity level
_SEVERITY_PATTERNS: dict[str, re.Pattern[str]] = {
    "CRITICAL": re.compile(r"\b(CRITICAL|FATAL)\b", re.IGNORECASE),
    "ERROR": re.compile(r"\bERROR\b", re.IGNORECASE),
    "WARNING": re.compile(r"\b(WARN(?:ING)?)\b", re.IGNORECASE),
    "INFO": re.compile(r"\bINFO\b", re.IGNORECASE),
    "DEBUG": re.compile(r"\bDEBUG\b", re.IGNORECASE),
}

# Broad date patterns commonly found in log lines
_DATE_RE = re.compile(
    r"(\d{4}-\d{2}-\d{2})"          # 2024-12-01
    r"|(\d{2}/\d{2}/\d{4})"          # 12/01/2024
    r"|(\d{2}-\w{3}-\d{4})"          # 01-Dec-2024
)

_SUPPORTED_EXTENSIONS = {".log", ".txt", ".csv", ".out"}


@dataclass
class ParseResult:
    source: str
    total_lines: int = 0
    matched_lines: list[str] = field(default_factory=list)
    severity_counts: dict[str, int] = field(default_factory=dict)
    top_messages: list[tuple[int, str]] = field(default_factory=list)


def parse(
    path: str | Path,
    *,
    severity: str | None = None,
    since: date | None = None,
    until: date | None = None,
    pattern: str | None = None,
    top_n: int = 10,
) -> list[ParseResult]:
    """Parse one file or all log files in a directory.

    Returns one ParseResult per file processed.
    """
    target = Path(path)
    if not target.exists():
        raise FileNotFoundError(f"Path not found: {target}")

    files = _collect_files(target)
    if not files:
        raise ValueError(f"No supported log files found under: {target}")

    custom_re = re.compile(pattern, re.IGNORECASE) if pattern else None
    sev_re = _SEVERITY_PATTERNS.get(severity.upper()) if severity else None

    results = []
    for f in files:
        results.append(_parse_file(f, sev_re, since, until, custom_re, top_n))
    return results


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------

def _collect_files(target: Path) -> list[Path]:
    if target.is_file():
        return [target]
    return [
        p for p in target.rglob("*")
        if p.is_file() and p.suffix.lower() in _SUPPORTED_EXTENSIONS
    ]


def _parse_file(
    path: Path,
    sev_re: re.Pattern[str] | None,
    since: date | None,
    until: date | None,
    custom_re: re.Pattern[str] | None,
    top_n: int,
) -> ParseResult:
    result = ParseResult(source=str(path))
    freq: dict[str, int] = {}

    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as exc:
        raise OSError(f"Cannot read {path}: {exc}") from exc

    result.total_lines = len(lines)

    for line in lines:
        if not line.strip():
            continue

        # Date range filter — skip lines outside window if filter is active
        if since or until:
            line_date = _extract_date(line)
            if line_date:
                if since and line_date < since:
                    continue
                if until and line_date > until:
                    continue

        # Severity filter
        if sev_re and not sev_re.search(line):
            continue

        # Custom pattern filter
        if custom_re and not custom_re.search(line):
            continue

        result.matched_lines.append(line)

        # Tally severity for summary
        for sev_name, pat in _SEVERITY_PATTERNS.items():
            if pat.search(line):
                result.severity_counts[sev_name] = (
                    result.severity_counts.get(sev_name, 0) + 1
                )
                break

        # Frequency tracking (normalise timestamps out of key)
        key = _normalise_line(line)
        freq[key] = freq.get(key, 0) + 1

    result.top_messages = sorted(freq.items(), key=lambda x: x[1], reverse=True)[
        :top_n
    ]
    return result


def _extract_date(line: str) -> date | None:
    m = _DATE_RE.search(line)
    if not m:
        return None
    raw = m.group(0)
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%b-%Y"):
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    return None


def _normalise_line(line: str) -> str:
    """Strip timestamps and hex addresses so duplicate messages cluster."""
    line = re.sub(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}", "", line)
    line = re.sub(r"\b0x[0-9a-fA-F]+\b", "0xADDR", line)
    line = re.sub(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", "IP", line)
    return line.strip()
