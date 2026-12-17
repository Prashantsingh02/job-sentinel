"""What the readers ask each job site for, taken from the active settings profile.

Added 2026-12-17 so the same bot can serve a different job family (first user: a software-development
copy for a friend of the owner).

How it works
- A profile in config/settings.yaml MAY have a `search:` section:
      search:
        label: software development        # used in Telegram / email headers
        terms: [software, developer]       # site searches limited to India (filter, "India" location, ...)
        world_terms: [software, developer] # site searches with no India limit (optional; default = terms)
        title_prefilter: 'software|developer|...'   # regex: is a listed title worth opening?
  and MAY have `extra_exclude_title_patterns:` (added to the default title exclusions).
- A profile WITHOUT `search:` (the owner's `cybersecurity`) changes nothing: every reader keeps its
  own built-in security terms and title pre-filter, exactly as before this module existed.

`src/main.py` calls configure() after reading settings. Scripts that never call it (validate,
audit) read the active profile from config/settings.yaml on first use.
"""
from __future__ import annotations

import re
import threading
from pathlib import Path

import yaml

SETTINGS = Path(__file__).resolve().parents[1] / "config" / "settings.yaml"
DEFAULT_LABEL = "cybersecurity"

_lock = threading.Lock()
_state: dict | None = None      # None = not configured yet (load from settings.yaml on first use)


def _build(search: dict | None, exclude_title_patterns: list[str] | None) -> dict:
    search = search or {}
    terms = [str(t) for t in (search.get("terms") or []) if str(t).strip()]
    world = [str(t) for t in (search.get("world_terms") or []) if str(t).strip()] or terms
    pre = search.get("title_prefilter")
    return {
        "label": str(search.get("label") or DEFAULT_LABEL),
        "terms": terms or None,                 # None = reader keeps its built-in list
        "world_terms": world or None,
        "prefilter": re.compile(pre, re.IGNORECASE) if pre else None,
        "excludes": ([re.compile(p, re.IGNORECASE) for p in exclude_title_patterns]
                     if exclude_title_patterns is not None else None),
    }


def configure(search: dict | None, exclude_title_patterns: list[str] | None = None) -> None:
    """Set the active search profile (main.load_settings calls this)."""
    global _state
    with _lock:
        _state = _build(search, exclude_title_patterns)


def reset() -> None:
    """Built-in behaviour (the cybersecurity defaults of every reader). Used by tests."""
    configure(None, None)


def _current() -> dict:
    global _state
    with _lock:
        if _state is None:
            _state = _load_from_settings()
        return _state


def _load_from_settings() -> dict:
    try:
        raw = yaml.safe_load(SETTINGS.read_text("utf-8")) or {}
        prof = (raw.get("profiles") or {}).get(raw.get("active_profile")) or {}
    except (OSError, yaml.YAMLError):
        prof = {}
    from .matcher import DEFAULT_EXCLUDE_TITLE_PATTERNS
    excl = None
    if "exclude_title_patterns" in prof or prof.get("extra_exclude_title_patterns"):
        excl = list(prof.get("exclude_title_patterns") or DEFAULT_EXCLUDE_TITLE_PATTERNS) \
            + list(prof.get("extra_exclude_title_patterns") or [])
    return _build(prof.get("search"), excl)


# ------------------------------------------------------------------ used by the readers ---

def terms(builtin: list[str], worldwide: bool = False) -> list[str]:
    """Search words for one site. `builtin` = the reader's own (security) list."""
    s = _current()
    chosen = s["world_terms"] if worldwide else s["terms"]
    return list(chosen) if chosen else list(builtin)


def title_prefilter(builtin: re.Pattern) -> re.Pattern:
    """Regex deciding whether a listed title is worth opening."""
    return _current()["prefilter"] or builtin


def title_excludes(builtin: list[re.Pattern]) -> list[re.Pattern]:
    """Title-exclusion patterns used before opening a job page (same list the matcher uses)."""
    return _current()["excludes"] or builtin


def label() -> str:
    """Words for message headers, e.g. 'cybersecurity' -> '5 new cybersecurity jobs'."""
    return _current()["label"]


def is_custom() -> bool:
    """True when the active profile replaces the readers' built-in search words."""
    return _current()["terms"] is not None
