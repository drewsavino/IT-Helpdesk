"""Tests for users.py — uses a temporary SQLite DB via monkeypatching."""

import pytest
from it_helpdesk import config, db, users


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    """Redirect all DB operations to a throwaway file for each test."""
    db_path = tmp_path / "test.db"
    monkeypatch.setattr(config, "DB_PATH", db_path)
    db.init_db(db_path)
    yield db_path


def _make_user(username="jdoe", **kwargs):
    defaults = dict(
        display_name="Jane Doe",
        email="jdoe@example.com",
        department="IT",
    )
    defaults.update(kwargs)
    return users.create_user(username, **defaults)


def test_create_user_returns_dict():
    user = _make_user()
    assert user["username"] == "jdoe"
    assert user["status"] == "active"
    assert "created_at" in user


def test_duplicate_username_raises():
    _make_user()
    with pytest.raises(ValueError, match="already exists"):
        _make_user()


def test_invalid_email_raises():
    with pytest.raises(ValueError, match="email"):
        users.create_user("asmith", "Alice Smith", "not-an-email", "HR")


def test_invalid_username_raises():
    with pytest.raises(ValueError, match="Username"):
        users.create_user("a b", "Bad Name", "a@b.com", "IT")


def test_get_user_not_found():
    with pytest.raises(KeyError):
        users.get_user("nobody")


def test_list_users_empty():
    assert users.list_users() == []


def test_list_users_returns_all():
    _make_user("alice", display_name="Alice", email="alice@x.com")
    _make_user("bob", display_name="Bob", email="bob@x.com")
    result = users.list_users()
    assert len(result) == 2


def test_list_users_by_department():
    _make_user("alice", display_name="Alice", email="a@x.com", department="HR")
    _make_user("bob", display_name="Bob", email="b@x.com", department="IT")
    result = users.list_users(department="HR")
    assert len(result) == 1
    assert result[0]["username"] == "alice"


def test_disable_user():
    _make_user()
    users.disable_user("jdoe")
    user = users.get_user("jdoe")
    assert user["status"] == "disabled"


def test_disable_nonexistent_raises():
    with pytest.raises(KeyError):
        users.disable_user("ghost")


def test_reset_password_returns_string():
    _make_user()
    pw = users.reset_password("jdoe")
    assert isinstance(pw, str)
    assert len(pw) >= 16


def test_reset_password_nonexistent_raises():
    with pytest.raises(KeyError):
        users.reset_password("ghost")


def test_search_by_username():
    _make_user("jdoe")
    result = users.search_users("jdo")
    assert any(u["username"] == "jdoe" for u in result)


def test_search_by_email():
    _make_user("jdoe")
    result = users.search_users("example.com")
    assert len(result) == 1


def test_search_no_results():
    _make_user("jdoe")
    result = users.search_users("zzznomatch")
    assert result == []
