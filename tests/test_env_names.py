"""MEDIA2API_* names are read first; the old FLOW2API_* names keep working."""

from datetime import timedelta

import pytest

from src.core.env import get_env


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for name in ("UPLOAD_CACHE_HOURS", "ERROR_BAN_REST_MINUTES", "MUSE2API_DIR", "DESKTOP_ENABLED", "CHROME_SANDBOX"):
        monkeypatch.delenv("MEDIA2API_" + name, raising=False)
        monkeypatch.delenv("FLOW2API_" + name, raising=False)


def test_new_name_wins_and_old_name_is_the_fallback(monkeypatch):
    assert get_env("UPLOAD_CACHE_HOURS", "d") == "d"
    monkeypatch.setenv("FLOW2API_UPLOAD_CACHE_HOURS", "old")
    assert get_env("UPLOAD_CACHE_HOURS", "d") == "old"
    monkeypatch.setenv("MEDIA2API_UPLOAD_CACHE_HOURS", "new")
    assert get_env("UPLOAD_CACHE_HOURS", "d") == "new"


def test_an_empty_new_value_is_still_an_explicit_choice(monkeypatch):
    monkeypatch.setenv("FLOW2API_UPLOAD_CACHE_HOURS", "5")
    monkeypatch.setenv("MEDIA2API_UPLOAD_CACHE_HOURS", "")
    assert get_env("UPLOAD_CACHE_HOURS", "d") == ""


def test_upload_cache_lifetime_follows_either_name(monkeypatch):
    from src.services.upload_cache import ttl_seconds

    assert ttl_seconds() == 24 * 3600
    monkeypatch.setenv("FLOW2API_UPLOAD_CACHE_HOURS", "3")
    assert ttl_seconds() == 3 * 3600
    monkeypatch.setenv("MEDIA2API_UPLOAD_CACHE_HOURS", "0")
    assert ttl_seconds() == 0


def test_error_ban_rest_follows_either_name(monkeypatch):
    from src.services.token_manager import TokenManager

    monkeypatch.setenv("FLOW2API_ERROR_BAN_REST_MINUTES", "10")
    assert TokenManager.error_ban_rest() == timedelta(minutes=10)
    monkeypatch.setenv("MEDIA2API_ERROR_BAN_REST_MINUTES", "0")
    assert TokenManager.error_ban_rest() is None


def test_desktop_switch_follows_either_name(monkeypatch):
    from src.api.browser_desktop import desktop_enabled

    assert desktop_enabled() is False
    monkeypatch.setenv("FLOW2API_DESKTOP_ENABLED", "1")
    assert desktop_enabled() is True
    monkeypatch.setenv("MEDIA2API_DESKTOP_ENABLED", "0")
    assert desktop_enabled() is False


def test_muse_folder_comes_from_either_name(monkeypatch, tmp_path):
    from src.providers.muse import local_gateway_folders

    old, new = tmp_path / "old", tmp_path / "new"
    monkeypatch.setenv("FLOW2API_MUSE2API_DIR", str(old))
    assert local_gateway_folders()[0] == old
    monkeypatch.setenv("MEDIA2API_MUSE2API_DIR", str(new))
    assert local_gateway_folders()[0] == new
