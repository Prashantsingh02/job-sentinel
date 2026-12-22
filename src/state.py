"""Seen-jobs state: guarantees each job is notified exactly once.

Stored as JSON committed back to the repo by the GitHub Action, so state
survives between runs with zero external infrastructure.

Edge cases:
- Atomic write (tmp + os.replace) so a crashed run can't corrupt state.
- Pruning: entries first seen more than RETENTION_DAYS (30) ago are dropped. A pruned job
  that is still listed counts as new again: the freshness rule keeps it silent when its
  posting date is known and old; a job with no date at all is sent again.
- Corrupt/missing file => start fresh (first run notifies everything once).
"""
from __future__ import annotations

import json
import logging
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

log = logging.getLogger("state")

RETENTION_DAYS = 30    # owner 2026-12-22 (was 180): a job seen 30+ days ago is forgotten; if it is still
                       #   listed, the freshness rule (main.py, FRESH_DAYS) remembers it silently when its
                       #   date is known and old; jobs with NO date are sent again
POSTED = "posted:"     # key prefix: "posted:<fingerprint>" -> the job's last known posting date (ISO)
LISTED = "listed:"     # key prefix: "listed:<fingerprint>" -> last day a job with only a "last changed"
                       #   date was still listed (kept remembered while listed; owner, 2026-12-22)


class SeenStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._data: dict[str, str] = {}   # fingerprint -> ISO date first seen
        self._load()

    def _load(self) -> None:
        try:
            self._data = json.loads(self.path.read_text("utf-8"))
            if not isinstance(self._data, dict):
                raise ValueError("state root must be an object")
            # Drop malformed entries (e.g. a hand-edited null) so prune() can't crash save().
            self._data = {str(k): v for k, v in self._data.items() if isinstance(v, str)}
        except FileNotFoundError:
            log.info("No state file at %s — first run.", self.path)
            self._data = {}
        except (ValueError, json.JSONDecodeError) as e:
            log.error("Corrupt state file (%s) — starting fresh.", e)
            self._data = {}

    def is_new(self, fingerprint: str) -> bool:
        return fingerprint not in self._data

    def mark(self, fingerprint: str, posted: date | None = None) -> None:
        self._data[fingerprint] = datetime.now(timezone.utc).date().isoformat()
        self.note_posted(fingerprint, posted)

    # Re-alert on a new posting date (owner, 2026-12-22). Only real calendar dates are stored
    # (dates.absolute_posted); jobs without one keep the old behaviour (seen once = never again).
    def posted(self, fingerprint: str) -> date | None:
        v = self._data.get(POSTED + fingerprint)
        try:
            return date.fromisoformat(v) if v else None
        except ValueError:
            return None

    def note_posted(self, fingerprint: str, posted: date | None) -> None:
        if posted is None:
            return
        old = self.posted(fingerprint)
        if old is None or posted > old:
            self._data[POSTED + fingerprint] = posted.isoformat()

    def touch(self, fingerprint: str) -> None:
        """Still listed today: keep remembering it (jobs whose only date is a "last changed" date)."""
        self._data[LISTED + fingerprint] = datetime.now(timezone.utc).date().isoformat()

    def first_seen(self, fingerprint: str) -> date | None:
        v = self._data.get(fingerprint)
        try:
            return date.fromisoformat(v) if v else None
        except ValueError:
            return None

    def reposted(self, fingerprint: str, posted: date | None) -> bool:
        """A job seen before whose posting date is now LATER than the one remembered."""
        old = self.posted(fingerprint)
        return posted is not None and old is not None and not self.is_new(fingerprint) and posted > old

    def prune(self) -> int:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=RETENTION_DAYS)).date().isoformat()
        before = len(self._data)
        # Seen ids go by their first-seen date. A "posted:<id>" date goes with its id, never by its
        # own value: an old posting date must survive, or a repost of a long-open job is lost.
        # A "listed:<id>" date (last day still listed) keeps its id too.
        def _id(k: str) -> str:
            return k[len(POSTED):] if k.startswith(POSTED) else k[len(LISTED):] if k.startswith(LISTED) else k
        ids = {k for k, v in self._data.items() if _id(k) == k and isinstance(v, str) and v >= cutoff}
        ids |= {_id(k) for k, v in self._data.items() if k.startswith(LISTED) and isinstance(v, str) and v >= cutoff}
        self._data = {k: v for k, v in self._data.items() if isinstance(v, str) and _id(k) in ids}
        return before - len(self._data)

    def save(self) -> None:
        self.prune()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._data, indent=0, sort_keys=True), "utf-8")
        os.replace(tmp, self.path)
        log.info("State saved: %d fingerprints.", sum(1 for k in self._data if not k.startswith((POSTED, LISTED))))
