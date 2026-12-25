"""Phenom careers sites (P&G, Disney, Roche, Snowflake, Siemens Healthineers, OpenText ...).

Built 2026-12-22 from the requests and replies Prashant captured in his Chrome (described, not
saved raw: check against a saved reply before relying on field details).

  POST https://{host}/widgets   JSON body:
    {"lang": L, "deviceType": "desktop", "country": C, "pageName": "search-results",
     "ddoKey": "refineSearch", "from": N, "size": 50, "jobs": true, "counts": true,
     "all_fields": ["country", "city"], "global": true, "siteType": "external",
     "pageId": "page20", "jdsource": "facets", "keywords": "",
     "selected_fields": {"country": [F]}, "refNum": R}
  reply: refineSearch.totalHits, refineSearch.data.jobs[] with jobId, jobSeqNo, title,
         cityStateCountry, multi_location, postedDate (ISO)
  paging: "from"; sorting is ignored by the site (the freshness rule in main.py uses postedDate)
  job link: https://{host}{path}/job/{id}/{Title-Slug}
refNum (R) is in each site's page HTML (window.phApp). /widgets is not disallowed in robots.txt.

Config (companies.yaml), one `phenom:` block:
  phenom: {host: www.pgcareers.com, path: /in/en, refnum: PGBPGNGLOBAL, lang: en_in, country: in,
           india: India, id_field: jobId}
`india` is the site's country-filter value for India ("India", or "IND" on OpenText).
`id_field` is the field used in job links: jobId on most sites, jobSeqNo on Roche and Snowflake.

The site's India filter can include multi-location jobs led from another country (Roche): the job's
location is its own location plus its other locations, and the matcher's location rule decides.
"""
from __future__ import annotations

import logging
import re
from typing import Iterable

from ..http_client import post_json
from ..models import Company, Job

log = logging.getLogger("ats.phenom")

PAGE = 50
MAX_PAGES = 60          # 3000 jobs; the biggest India total seen is 1,380 (IDFC FIRST Bank, 2026-12-25)


def _cfg(company: Company) -> dict:
    c = dict(company.phenom or {})
    missing = [k for k in ("host", "path", "refnum", "lang", "country", "india") if not c.get(k)]
    if missing:
        raise ValueError(f"{company.name}: phenom needs {', '.join(missing)}")
    c.setdefault("id_field", "jobId")
    c["path"] = "/" + str(c["path"]).strip("/")
    return c


def body(c: dict, start: int) -> dict:
    return {
        "lang": c["lang"], "deviceType": "desktop", "country": c["country"],
        "pageName": "search-results", "ddoKey": "refineSearch", "from": start, "size": PAGE,
        "jobs": True, "counts": True, "all_fields": ["country", "city"], "global": True,
        "siteType": "external", "pageId": "page20", "jdsource": "facets", "keywords": "",
        "selected_fields": {"country": [c["india"]]}, "refNum": c["refnum"],
    }


def _slug(title: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "-", title).strip("-")


_IND = re.compile(r",\s*IND$")        # OpenText writes the country as "IND" ("Mangalore, IND")


def _place(text: str) -> str:
    return _IND.sub(", India", text.strip())


def _locations(j: dict) -> str:
    """Own location first, then any other locations (multi_location may be strings or dicts)."""
    out = [_place(str(j.get("cityStateCountry") or ""))]
    for m in j.get("multi_location") or []:
        if isinstance(m, dict):
            m = m.get("cityStateCountry") or m.get("location") or ""
        m = _place(str(m))
        if m and m not in out:
            out.append(m)
    # The search asked for India jobs only: a job with no location text is taken as India (like
    # SuccessFactors table mode); the matcher's location rule still judges every other value.
    return "; ".join(x for x in out if x) or "India"


def fetch(company: Company) -> Iterable[Job]:
    c = _cfg(company)
    url = f"https://{c['host']}/widgets"
    start, seen = 0, set()
    for _ in range(MAX_PAGES):
        data = post_json(url, body(c, start))
        if not isinstance(data, dict) or "refineSearch" not in data:
            # wrong refNum or a changed reply: fail loudly instead of reporting 0 jobs
            raise ValueError(f"{company.name}: Phenom reply has no refineSearch (refNum or reply format changed?)")
        res = data.get("refineSearch") or {}
        jobs = ((res.get("data") or {}).get("jobs")) or []
        total = int(res.get("totalHits") or 0)
        if not jobs:
            break
        from . import note_listed
        note_listed(company, total or len(jobs))
        for j in jobs:
            jid = str(j.get(c["id_field"]) or j.get("jobId") or j.get("jobSeqNo") or "").strip()
            title = str(j.get("title") or "").strip()
            if not jid or not title or jid in seen:
                continue
            seen.add(jid)
            yield Job(
                company=company.name, title=title,
                url=f"https://{c['host']}{c['path']}/job/{jid}/{_slug(title)}",
                location=_locations(j),
                posted_at=str(j.get("postedDate") or "")[:10],
                remote="remote" in _locations(j).lower(),
                source_id=jid,
            )
        start += len(jobs)          # by what came back: a site that sends fewer than 50 loses nothing
        if total and start >= total:
            break
    else:
        log.warning("%s: Phenom stopped after %d pages (%d jobs); total said %s", company.name, MAX_PAGES, start, total)
