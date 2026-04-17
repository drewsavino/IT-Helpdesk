"""Tests for kb.py."""

import pytest
from it_helpdesk import config, db, kb


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    monkeypatch.setattr(config, "DB_PATH", db_path)
    db.init_db(db_path)
    yield db_path


def _add(title="Reset VPN", tags="network,vpn", body="Step 1. Step 2."):
    return kb.add_article(title, tags, body)


def test_add_returns_dict_with_id():
    art = _add()
    assert "id" in art
    assert art["title"] == "Reset VPN"


def test_get_article():
    art = _add()
    fetched = kb.get_article(art["id"])
    assert fetched["title"] == art["title"]


def test_get_article_not_found():
    with pytest.raises(KeyError):
        kb.get_article(9999)


def test_list_articles_empty():
    assert kb.list_articles() == []


def test_list_articles_returns_all():
    _add("A", body="body a")
    _add("B", body="body b")
    assert len(kb.list_articles()) == 2


def test_list_articles_sorted_by_title():
    _add("Zebra", body="z")
    _add("Alpha", body="a")
    titles = [a["title"] for a in kb.list_articles()]
    assert titles == sorted(titles, key=str.lower)


def test_search_by_title_keyword():
    _add("Fix VPN Issues", body="Connect to server.")
    results = kb.search_articles("VPN")
    assert len(results) == 1


def test_search_by_body_keyword():
    _add("Network Guide", body="VPN connectivity troubleshooting steps.")
    results = kb.search_articles("troubleshoot")
    assert len(results) == 1


def test_search_no_results():
    _add()
    assert kb.search_articles("zzzunknown") == []


def test_search_with_tag_filter():
    _add("A", tags="network,vpn", body="a body")
    _add("B", tags="hardware", body="b body")
    results = kb.search_articles("body", tag="vpn")
    assert len(results) == 1
    assert results[0]["title"] == "A"


def test_update_title():
    art = _add()
    updated = kb.update_article(art["id"], title="Updated Title")
    assert updated["title"] == "Updated Title"
    assert updated["body"] == art["body"]


def test_update_tags_normalised():
    art = _add()
    updated = kb.update_article(art["id"], tags="  Network , VPN ")
    assert updated["tags"] == "network,vpn"


def test_update_nonexistent_raises():
    with pytest.raises(KeyError):
        kb.update_article(9999, title="X")


def test_delete_article():
    art = _add()
    kb.delete_article(art["id"])
    with pytest.raises(KeyError):
        kb.get_article(art["id"])


def test_delete_nonexistent_raises():
    with pytest.raises(KeyError):
        kb.delete_article(9999)


def test_empty_title_raises():
    with pytest.raises(ValueError, match="title"):
        kb.add_article("", "tag", "body")


def test_empty_body_raises():
    with pytest.raises(ValueError, match="body"):
        kb.add_article("Title", "tag", "")


def test_suggest_returns_relevant_articles():
    _add("Wi-Fi Troubleshooting", tags="network,wifi", body="Check adapter settings.")
    _add("Printer Guide", tags="hardware,printer", body="Clear the print queue.")
    results = kb.suggest("Network", ["wifi", "disconnecting"])
    assert any("Wi-Fi" in a["title"] for a in results)


def test_suggest_empty_db_returns_empty():
    results = kb.suggest("Network", ["wifi"])
    assert results == []


def test_seed_if_empty_populates_articles():
    kb.seed_if_empty()
    articles = kb.list_articles()
    assert len(articles) > 0


def test_seed_if_empty_is_idempotent():
    kb.seed_if_empty()
    count_first = len(kb.list_articles())
    kb.seed_if_empty()
    count_second = len(kb.list_articles())
    assert count_first == count_second
