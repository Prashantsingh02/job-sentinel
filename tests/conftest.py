"""Shared test setup."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import enrich  # noqa: E402


@pytest.fixture(autouse=True)
def _fresh_robots_cache():
    """robots.txt rules are remembered per run (src/enrich.py); each test starts clean."""
    for name in ("_ROBOTS", "_host_last"):
        getattr(enrich, name, {}).clear()
    yield
    for name in ("_ROBOTS", "_host_last"):
        getattr(enrich, name, {}).clear()
