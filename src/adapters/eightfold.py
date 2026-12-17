"""Eightfold careers sites (Qualcomm, Microsoft, HP, Lam Research, Lockheed Martin, Eaton, Ericsson...).

Verified on careers.qualcomm.com 2026-12-09 (Prashant saved the real response):
  GET https://{host}/api/pcsx/search?domain={domain}&start={N}&query={term}&location=India
  -> {"status":200, "data": {"count": 522, "positions": [ {"id": 446721694951, "name": "...",
      "locations": ["Bangalore, India"], "standardizedLocations": [...], "postedTs": 1796688000,
      "department": "...", "workLocationOption": "onsite", "positionUrl": "/careers/job/446721694951"} ]}}
  10 positions per page; the location=India filter is applied by the site.
  (The older /api/apply/v2/jobs answered "Not authorized for PCSX".)
No job description in this feed: matching uses title + location (experience unknown = kept).
Config: eightfold_host (e.g. careers.qualcomm.com) and eightfold_domain (e.g. qualcomm.com).
"""
from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timezone
from typing import Iterable
from urllib.parse import urlencode

from ..http_client import HttpError, get_json
from ..models import Company, Job
from .. import search_profile

log = logging.getLogger("ats.eightfold")

PAGE = 10
MAX_PAGES_PER_TERM = 10
TERMS = ["security", "cyber", "SOC", "vulnerability"]
GAP_S = 2.5          # Qualcomm and Microsoft answered 429 to back-to-back requests (validate 2026-12-09)
_lock = threading.Lock()
_last: dict[str, float] = {}


def _get(company: Company, url: str):
    host = company.eightfold_host
    with _lock:
        wait = GAP_S - (time.monotonic() - _last.get(host, 0.0))
        _last[host] = time.monotonic() + max(wait, 0)
    if wait > 0:
        time.sleep(wait)
    return get_json(url, max_429_retries=1)   # blocked: one short retry, then skip this search


def _url(company: Company, term: str, start: int) -> str:
    q = {"domain": company.eightfold_domain, "start": start, "query": term, "location": "India"}
    return f"https://{company.eightfold_host}/api/pcsx/search?{urlencode(q)}"


def _date(ts) -> str:
    try:
        return datetime.fromtimestamp(int(ts), tz=timezone.utc).date().isoformat()
    except (TypeError, ValueError, OSError):
        return ""


def fetch(company: Company) -> Iterable[Job]:
    if not company.eightfold_host or not company.eightfold_domain:
        raise HttpError(f"{company.name}: eightfold_host and eightfold_domain are required")
    seen: set[str] = set()
    for term in (terms := search_profile.terms(TERMS)):   # profile words (settings.yaml) or built-in
        for page in range(MAX_PAGES_PER_TERM):
            try:
                d = _get(company, _url(company, term, page * PAGE))
            except HttpError:
                if term == terms[0] and page == 0:
                    raise
                break
            data = (d or {}).get("data") or {}
            if not data and (d or {}).get("message"):
                raise HttpError(f"{company.name}: Eightfold says: {d['message']}")
            positions = data.get("positions") or []
            if not positions:
                break
            for p in positions:
                pid = "" if p.get("id") is None else str(p["id"])
                if not pid or pid in seen:
                    continue
                seen.add(pid)
                locs = p.get("locations") or p.get("standardizedLocations") or []
                loc = " | ".join(str(x) for x in locs)
                path = p.get("positionUrl") or f"/careers/job/{pid}"
                url = path if path.startswith("http") else f"https://{company.eightfold_host}{path}?domain={company.eightfold_domain}"
                yield Job(company=company.name, title=(p.get("name") or "").strip(), url=url, location=loc,
                          description=str(p.get("department") or ""), posted_at=_date(p.get("postedTs")),
                          remote=(p.get("workLocationOption") or "").lower() == "remote" or "remote" in loc.lower(),
                          source_id=pid)
            if (page + 1) * PAGE >= int(data.get("count") or 0):
                break
