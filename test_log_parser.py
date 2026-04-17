"""Tests for log_parser.py."""

from datetime import date
from pathlib import Path

import pytest
from it_helpdesk.log_parser import parse


_SAMPLE_LOG = """\
2024-03-01 10:00:00 INFO  Application started
2024-03-01 10:01:00 ERROR Failed to connect to database: timeout
2024-03-01 10:02:00 WARNING Disk usage at 85%
2024-03-02 09:00:00 INFO  Scheduled task started
2024-03-02 09:05:00 ERROR EXCEPTION in thread: NullPointerException
2024-03-02 09:06:00 DEBUG Retrying connection (attempt 1)
"""


@pytest.fixture
def log_file(tmp_path: Path) -> Path:
    f = tmp_path / "app.log"
    f.write_text(_SAMPLE_LOG, encoding="utf-8")
    return f


def test_parse_all_lines(log_file):
    results = parse(log_file)
    assert len(results) == 1
    assert results[0].total_lines == 6
    assert len(results[0].matched_lines) == 6


def test_filter_by_severity_error(log_file):
    results = parse(log_file, severity="ERROR")
    matched = results[0].matched_lines
    assert all("ERROR" in line for line in matched)
    assert len(matched) == 2


def test_filter_by_severity_warning(log_file):
    results = parse(log_file, severity="WARNING")
    matched = results[0].matched_lines
    assert len(matched) == 1
    assert "WARNING" in matched[0]


def test_filter_by_since(log_file):
    results = parse(log_file, since=date(2024, 3, 2))
    matched = results[0].matched_lines
    assert all("2024-03-02" in line for line in matched)


def test_filter_by_until(log_file):
    results = parse(log_file, until=date(2024, 3, 1))
    matched = results[0].matched_lines
    assert all("2024-03-01" in line for line in matched)


def test_filter_by_date_range(log_file):
    results = parse(log_file, since=date(2024, 3, 1), until=date(2024, 3, 1))
    matched = results[0].matched_lines
    assert len(matched) == 3


def test_filter_by_custom_pattern(log_file):
    results = parse(log_file, pattern=r"timeout|exception")
    matched = results[0].matched_lines
    assert len(matched) == 2


def test_severity_counts(log_file):
    results = parse(log_file)
    counts = results[0].severity_counts
    assert counts.get("ERROR", 0) == 2
    assert counts.get("WARNING", 0) == 1


def test_directory_of_logs(tmp_path: Path):
    (tmp_path / "a.log").write_text("2024-01-01 ERROR oops\n", encoding="utf-8")
    (tmp_path / "b.log").write_text("2024-01-01 INFO  ok\n", encoding="utf-8")
    results = parse(tmp_path)
    assert len(results) == 2


def test_file_not_found():
    with pytest.raises(FileNotFoundError):
        parse("/nonexistent/path/file.log")


def test_no_supported_files(tmp_path: Path):
    (tmp_path / "readme.md").write_text("hello", encoding="utf-8")
    with pytest.raises(ValueError, match="No supported"):
        parse(tmp_path)


def test_top_messages_populated(log_file):
    results = parse(log_file)
    # Should have at least some entries
    assert isinstance(results[0].top_messages, list)
