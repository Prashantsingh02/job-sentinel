"""Don't send the same role twice when a company posts it again under a new job id.

The seen-store keys on company + job id, so it never repeats one posting. But companies
re-post the same role (Macquarie 23358 / 25097, Schneider 122687 / 142185, Alstom ...) or
post it once per city (Accenture), and each copy got its own alert. To the reader those are
repeats. Rule (Rajat 2026-12-09, changed by the owner 2026-12-10):
  * within one run, postings with the same company + title are sent once; the other
    cities are added to the location (one alert lists every city);
  * a company + title already sent in the last REPOST_DAYS days is held back ONLY if every
    city in the new posting was already sent for that role. A posting with any new city is
    sent (owner: "if it is reposted in a different city, I don't want to miss that city").
    If no city can be read (empty location), the posting is sent. Spellings are compared as
    written, so "Bangalore" vs "Bengaluru" counts as new and is sent: errs towards sending.
    Whole place names are compared ("Mumbai" is not "Navi Mumbai"; see city_words).
Held-back copies are marked seen, so they are not reconsidered every run.
"""
from __future__ import annotations

import datetime
import json
import logging
import pathlib
import re
import unicodedata

from .models import Job

log = logging.getLogger("dedupe")

REPOST_DAYS = 30
_NOISE = re.compile(r"[^a-z0-9]+")


def role_key(company: str, title: str) -> str:
    """company + title, case/punctuation/spacing ignored ("Sr." == "sr", "Engineer - I" == "engineer i")."""
    return f"{_NOISE.sub(' ', (company or '').lower()).strip()}|{_NOISE.sub(' ', (title or '').lower()).strip()}"


# Words that are not part of a city name: removed from each place before comparing.
_NOT_A_CITY = {"india", "in", "ind", "office", "remote", "hybrid", "onsite", "on", "site", "incl", "including",
               "location"}   # "Bangalore Location" = Bangalore
# Indian state names are not cities ("Hyderabad, Telangana" = Hyderabad). Goa, Delhi and
# Chandigarh are left out on purpose: they are also used as the city.
_STATES = {
    "andhra pradesh", "arunachal pradesh", "assam", "bihar", "chhattisgarh", "gujarat", "haryana",
    "himachal pradesh", "jharkhand", "karnataka", "kerala", "madhya pradesh", "maharashtra",
    "manipur", "meghalaya", "mizoram", "nagaland", "odisha", "orissa", "punjab", "rajasthan",
    "sikkim", "tamil nadu", "telangana", "tripura", "uttar pradesh", "uttarakhand", "west bengal",
}
# A part containing one of these hides cities we can't see ("Multiple Locations",
# "2 other locations", "Bengaluru + 3 more"): the WHOLE location then counts as unreadable,
# so the posting is always sent (review 2026-12-10: never hide a possible new city).
_UNREADABLE = {"multiple", "various", "locations", "other", "others", "more", "cities", "across",
               "anywhere", "global", "worldwide"}
_PLACE_SPLIT = re.compile(r"[,|;/()\[\]]+|\s+-\s+|\s+–\s+|\s+and\s+", re.IGNORECASE)


def city_words(location: str) -> set[str]:
    """Cities of a location, each as a whole place name:
    "Hyderabad, Bengaluru" -> {"hyderabad", "bengaluru"}; "Navi Mumbai, India" -> {"navi mumbai"}.
    Countries, Indian state names, 1-2 letter state/country codes ("KA", "IN"), numbers (postcodes, job ids) and
    "Location" are dropped. If any part hides cities ("Multiple Locations", "2 other locations",
    "+ 3 more"), the result is empty: the location counts as unreadable and is always sent. Accents are ignored (Telangāna).
    Whole names are compared, so "Mumbai" is NOT the same as "Navi Mumbai"."""
    text = unicodedata.normalize("NFKD", (location or "").lower())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    places: set[str] = set()
    for part in _PLACE_SPLIT.split(text):
        raw = _NOISE.sub(" ", part).split()
        if any(w in _UNREADABLE for w in raw):
            return set()          # some cities are hidden: treat the whole location as unreadable
        words = [w for w in raw if not w.isdigit() and w not in _NOT_A_CITY]
        if not words:
            continue
        name = " ".join(words)
        if len(name) <= 2 or name in _STATES:
            continue
        places.add(name)
    return places


def recently_sent(log_path: str | pathlib.Path, today: datetime.date,
                  days: int = REPOST_DAYS) -> dict[str, set[str]]:
    """role key -> cities (see city_words) of every location it was sent to, for jobs in sent_log.jsonl
    sent on or after today - days."""
    path = pathlib.Path(log_path)
    if not path.exists():
        return {}
    since = (today - datetime.timedelta(days=days)).isoformat()
    sent: dict[str, set[str]] = {}
    for line in path.read_text("utf-8", errors="replace").splitlines():
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if isinstance(rec, dict) and str(rec.get("sent_date") or "") >= since:
            key = role_key(str(rec.get("company") or ""), str(rec.get("title") or ""))
            sent.setdefault(key, set()).update(city_words(str(rec.get("location") or "")))
    return sent


def already_sent_here(job: Job, already_sent: dict[str, set[str]]) -> bool:
    """True only if this role was sent recently AND every city of this posting was among them."""
    cities = city_words(job.location)
    sent_cities = already_sent.get(role_key(job.company, job.title))
    return sent_cities is not None and bool(cities) and cities <= sent_cities


def collapse(jobs: list[Job], already_sent: dict[str, set[str]]
             ) -> tuple[list[Job], list[Job], dict[str, list[Job]]]:
    """Return (jobs to consider, held-back repeats, in-run copies).

    held-back repeats: same role and every city already sent; the caller marks them seen now.
    in-run copies: {fingerprint of the kept job: [copies in other cities]}. Their cities are
    added to the kept job's location. The caller marks them seen only once the kept job is
    delivered (or remembered as stale), so a job held back by the per-run cap or a Telegram
    failure keeps all its cities for the next run. Order of the input is kept.
    """
    keep: dict[str, Job] = {}
    held: list[Job] = []
    copies: dict[str, list[Job]] = {}
    for j in jobs:
        key = role_key(j.company, j.title)
        if already_sent_here(j, already_sent):
            held.append(j)
            continue
        first = keep.get(key)
        if first is None:
            keep[key] = j
            continue
        copies.setdefault(first.fingerprint, []).append(j)
        new_cities = city_words(j.location)
        if new_cities:
            missing = not new_cities <= city_words(first.location)
        else:   # no readable city: compare the text itself
            missing = bool(j.location) and j.location.lower() not in (first.location or "").lower()
        if missing:
            first.location = f"{first.location} | {j.location}" if first.location else j.location
    if held:
        log.info("Repost check: %d posting(s) held back (same role and every city already sent): %s",
                 len(held), "; ".join(f"{j.company} | {j.title}" for j in held[:20]))
    n = sum(len(v) for v in copies.values())
    if n:
        log.info("Repost check: %d copy/copies in other cities merged into one alert each.", n)
    return list(keep.values()), held, copies
