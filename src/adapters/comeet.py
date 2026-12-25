"""Comeet careers pages (Upwind, Coralogix).

Built from the real pages opened on 2026-12-25 (trimmed copies in tests/fixtures/comeet_*.html):
  GET https://www.comeet.com/jobs/{company}/{company uid}
One request: the page carries every open job, descriptions included, as
  COMPANY_POSITIONS_DATA = [ {"name", "uid", "department", "workplace_type": "On-site|Hybrid|Remote",
      "location": {"name", "city", "state", "country": "IN", "is_remote"} (every value may be null),
      "url_comeet_hosted_page", "time_updated",
      "custom_fields": {"details": [{"name": "Description", "value": "<html>"}, ...]}}, ... ]
"time_updated" is a last-changed date (it moves on jobs that were posted long before), not a posting date.
Config: slug = "{company}/{company uid}", e.g. upwind/49.004.
"""
from __future__ import annotations

import json
import re
from typing import Iterable

from ..http_client import HttpError, get_text
from ..matcher import clean_text
from ..models import Company, Job

PAGE = "https://www.comeet.com/jobs/{slug}"
_DATA = re.compile(r"\bCOMPANY_POSITIONS_DATA\s*=\s*")


def _positions(company: Company, page: str) -> list[dict]:
    m = _DATA.search(page)
    if not m:
        raise HttpError(f"{company.name}: no COMPANY_POSITIONS_DATA in the Comeet page (layout changed or wrong slug)")
    try:
        data, _ = json.JSONDecoder().raw_decode(page[m.end():])
    except ValueError as e:
        raise HttpError(f"{company.name}: Comeet job data can't be read: {e}") from e
    if not isinstance(data, list):
        raise HttpError(f"{company.name}: Comeet job data is not a list")
    return data


def _location(loc: dict, workplace: str) -> str:
    """Place name plus country. The country code "IN" is written "India": as bare text it is also
    Indiana ("Indianapolis, IN"). "Hybrid" is added because the ranking reads it from this text."""
    name = (loc.get("name") or loc.get("city") or "").strip()
    code = (loc.get("country") or "").strip().upper()
    country = "India" if code == "IN" else code
    if country == "India" and "india" in re.findall(r"[a-z]+", name.lower()):
        country = ""
    return ", ".join(p for p in (name, country, "Hybrid" if workplace.lower() == "hybrid" else "") if p)


def fetch(company: Company) -> Iterable[Job]:
    for p in _positions(company, get_text(PAGE.format(slug=company.slug.strip("/")), max_429_retries=1)):
        details = (p.get("custom_fields") or {}).get("details") or []
        yield Job(
            company=company.name,
            title=(p.get("name") or "").strip(),
            url=p.get("url_comeet_hosted_page") or p.get("url_active_page") or "",
            location=_location(p.get("location") or {}, p.get("workplace_type") or ""),
            description="\n".join(f"{d.get('name') or ''}\n{clean_text(d.get('value') or '')}" for d in details).strip(),
            posted_at=(p.get("time_updated") or "")[:10],
            date_is_posting=False,
            department=p.get("department") or "",
            remote=(p.get("workplace_type") or "").lower() == "remote",
            source_id=str(p.get("uid") or ""),
        )
