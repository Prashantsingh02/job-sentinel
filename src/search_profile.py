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
        remote_terms: [software engineer]  # Amazon / Microsoft worldwide remote searches (optional)
  and MAY have `extra_exclude_title_patterns:` (added to the default title exclusions) and
  `title_only: true` (keywords count only in the title; then a listed job is opened only when its
  title has a keyword, which replaces `title_prefilter`).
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


def _keyword_prefilter(keywords: list[str]) -> re.Pattern | None:
    """One regex = "the title contains one of these keywords" (same matching as the matcher)."""
    from .matcher import build_keyword_patterns
    pats = [p.pattern for _, p in build_keyword_patterns(keywords)]
    return re.compile("|".join(f"(?:{p})" for p in pats), re.IGNORECASE) if pats else None


def _build(search: dict | None, exclude_title_patterns: list[str] | None,
           title_keywords: list[str] | None = None) -> dict:
    search = search or {}
    terms = [str(t) for t in (search.get("terms") or []) if str(t).strip()]
    world = [str(t) for t in (search.get("world_terms") or []) if str(t).strip()] or terms
    remote = [str(t) for t in (search.get("remote_terms") or []) if str(t).strip()]
    pre = search.get("title_prefilter")
    # Title-only profiles: a job page is opened only if its title already has a keyword
    # (the matcher would reject it anyway), so the readers open far fewer pages.
    prefilter = _keyword_prefilter(title_keywords) if title_keywords else None
    if prefilter is None and pre:
        prefilter = re.compile(pre, re.IGNORECASE)
    return {
        "label": str(search.get("label") or DEFAULT_LABEL),
        "terms": terms or None,                 # None = reader keeps its built-in list
        "world_terms": world or None,
        "remote_terms": remote,
        "prefilter": prefilter,
        "excludes": ([re.compile(p, re.IGNORECASE) for p in exclude_title_patterns]
                     if exclude_title_patterns is not None else None),
    }


def configure(search: dict | None, exclude_title_patterns: list[str] | None = None,
              title_keywords: list[str] | None = None) -> None:
    """Set the active search profile (main.load_settings calls this)."""
    global _state
    with _lock:
        _state = _build(search, exclude_title_patterns, title_keywords)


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
        base = prof["exclude_title_patterns"] if "exclude_title_patterns" in prof else DEFAULT_EXCLUDE_TITLE_PATTERNS
        excl = list(base or []) + list(prof.get("extra_exclude_title_patterns") or [])
    kws = None
    if prof.get("title_only") is True:
        kws = list(prof.get("keywords") or []) + list(prof.get("product_keywords") or [])
    return _build(prof.get("search"), excl, kws)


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
    excl = _current()["excludes"]
    return builtin if excl is None else excl


def remote_terms() -> list[str]:
    """Extra words searched worldwide for remote roles (Amazon "virtual", Microsoft "work from home")."""
    return list(_current()["remote_terms"])


def label() -> str:
    """Words for message headers, e.g. 'cybersecurity' -> '5 new cybersecurity jobs'."""
    return _current()["label"]


def is_custom() -> bool:
    """True when the active profile replaces the readers' built-in search words."""
    return _current()["terms"] is not None
