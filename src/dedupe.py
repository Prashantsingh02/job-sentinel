"""Don't send the same role twice when a company posts it again under a new job id.

The seen-store keys on company + job id, so it never repeats one posting. But companies
re-post the same role (Macquarie 23358 / 25097, Schneider 122687 / 142185, Alstom ...) or
post it once per city (Accenture), and each copy got its own alert. To the reader those are
repeats. Rule (Rajat 2026-12-09):
  * within one run, postings with the same company + title are sent once; the other
    cities are added to the location;
  * a company + title already sent in the last REPOST_DAYS days is not sent again.
Held-back copies are marked seen, so they are not reconsidered every run.
"""
from __future__ import annotations

import datetime
import json
import logging
import pathlib
import re

from .models import Job

log = logging.getLogger("dedupe")

REPOST_DAYS = 30
_NOISE = re.compile(r"[^a-z0-9]+")


def role_key(company: str, title: str) -> str:
    """company + title, case/punctuation/spacing ignored ("Sr." == "sr", "Engineer - I" == "engineer i")."""
    return f"{_NOISE.sub(' ', (company or '').lower()).strip()}|{_NOISE.sub(' ', (title or '').lower()).strip()}"


def recently_sent(log_path: str | pathlib.Path, today: datetime.date, days: int = REPOST_DAYS) -> set[str]:
    """role keys of jobs in sent_log.jsonl sent on or after today - days."""
    path = pathlib.Path(log_path)
    if not path.exists():
        return set()
    since = (today - datetime.timedelta(days=days)).isoformat()
    keys: set[str] = set()
    for line in path.read_text("utf-8", errors="replace").splitlines():
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if isinstance(rec, dict) and str(rec.get("sent_date") or "") >= since:
            keys.add(role_key(str(rec.get("company") or ""), str(rec.get("title") or "")))
    return keys


def collapse(jobs: list[Job], already_sent: set[str]) -> tuple[list[Job], list[Job]]:
    """Return (jobs to consider, held-back copies). Order of the input is kept."""
    keep: dict[str, Job] = {}
    held: list[Job] = []
    for j in jobs:
        key = role_key(j.company, j.title)
        if key in already_sent:
            held.append(j)
            continue
        first = keep.get(key)
        if first is None:
            keep[key] = j
            continue
        held.append(j)
        if j.location and j.location.lower() not in (first.location or "").lower():
            first.location = f"{first.location} | {j.location}" if first.location else j.location
    if held:
        log.info("Repost check: %d posting(s) held back as copies of a role already sent or in this run: %s",
                 len(held), "; ".join(f"{j.company} | {j.title}" for j in held[:20]))
    return list(keep.values()), held
