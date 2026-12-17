"""Shared test setup."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import enrich, search_profile  # noqa: E402


@pytest.fixture(autouse=True)
def _fresh_robots_cache():
    """robots.txt rules are remembered per run (src/enrich.py); each test starts clean."""
    for name in ("_ROBOTS", "_host_last"):
        getattr(enrich, name, {}).clear()
    yield
    for name in ("_ROBOTS", "_host_last"):
        getattr(enrich, name, {}).clear()


@pytest.fixture(autouse=True)
def _builtin_search_profile(monkeypatch):
    """The tests check the cybersecurity rules, whatever profile config/settings.yaml makes active,
    so they pass in every copy of the bot (e.g. a software_development copy). Other profiles are
    tested by naming them (tests/test_search_profile.py)."""
    from src import main
    original = main.load_settings
    monkeypatch.setattr(main, "load_settings", lambda profile=None: original(profile or "cybersecurity"))
    search_profile.reset()
    yield
    search_profile.reset()
