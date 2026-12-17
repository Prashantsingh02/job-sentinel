"""Jibe careers sites (search front end, usually on iCIMS): AMD, and likely Schneider Electric,
PepsiCo, MSCI, ICE.

Built from the real careers.amd.com response Prashant saved (2026-12-09):
  GET https://{host}/api/jobs?keywords={term}&location=India&page={N}
  -> {"totalCount": 30, "count": 30, "jobs": [ {"data": {"req_id": "99660", "title": "...",
      "full_location": "Bangalore, India", "country": "India", "posted_date": "2026-11-26T04:54:00+0000",
      "description": "<html>", "qualifications": "...", "apply_url": "...", "slug": "..."}} ]}
  10 jobs per page; the site applies location=India. Full description included (experience check works).
Config: jibe_host (e.g. careers.amd.com); jibe_job_path only where the job-page format is verified
(AMD: /careers-home/jobs/), otherwise the feed's apply_url is used as the link.
"""
from __future__ import annotations

import html as htmllib
import logging
import re
from typing import Iterable
from urllib.parse import urlencode

from ..http_client import HttpError, get_json
from ..matcher import clean_text
from ..models import Company, Job
from .. import search_profile

# Descriptions keep their line breaks (clean_text): flattening them into one line made the
# experience check read the whole posting as one sentence (2026-12 audit).

log = logging.getLogger("ats.jibe")

PAGE = 10
MAX_PAGES_PER_TERM = 10
TERMS = ["security", "cyber", "SOC", "vulnerability"]
TAG = re.compile(r"<[^>]+>")


def _text(s) -> str:
    return re.sub(r"\s+", " ", htmllib.unescape(TAG.sub(" ", str(s or "")))).strip()


def fetch(company: Company) -> Iterable[Job]:
    host = (company.jibe_host or "").strip("/")
    if not host:
        raise HttpError(f"{company.name}: jibe_host is required")
    path = company.jibe_job_path        # only set where the job-page format is verified (AMD)
    seen: set[str] = set()
    for term in (terms := search_profile.terms(TERMS)):   # profile words (settings.yaml) or built-in
        for page in range(1, MAX_PAGES_PER_TERM + 1):
            url = f"https://{host}/api/jobs?{urlencode({'keywords': term, 'location': 'India', 'page': page})}"
            try:
                d = get_json(url, max_429_retries=1)
            except HttpError:
                if term == terms[0] and page == 1:
                    raise
                break
            if not isinstance(d, dict) or "jobs" not in d:
                if term == terms[0] and page == 1:
                    raise HttpError(f"{company.name}: {host}/api/jobs is not a Jibe job feed")
                break
            jobs = d.get("jobs") or []
            if not jobs:
                break
            for j in jobs:
                x = j.get("data", j) if isinstance(j, dict) else {}
                rid = str(x.get("req_id") or x.get("slug") or "")
                if not rid or rid in seen:
                    continue
                seen.add(rid)
                loc = x.get("full_location") or ", ".join(p for p in (x.get("city"), x.get("state"), x.get("country")) if p)
                if x.get("country") and x["country"].lower() not in loc.lower():
                    loc += f", {x['country']}"
                desc = "\n".join(clean_text(str(x.get(k) or "")) for k in ("description", "qualifications", "responsibilities"))
                if path:
                    link = f"https://{host}{path}{rid}"
                else:                                        # the feed's own apply link: always a real page
                    link = x.get("apply_url") or f"https://{host}/jobs/{rid}"
                yield Job(company=company.name, title=(x.get("title") or "").strip(),
                          url=link, location=loc, description=desc.strip()[:20000],
                          posted_at=str(x.get("posted_date") or "")[:10],
                          remote="remote" in (loc + " " + str(x.get("location_type") or "")).lower(), source_id=rid)
            total = int(d.get("totalCount") or d.get("count") or 0)
            if page * PAGE >= total:
                break
