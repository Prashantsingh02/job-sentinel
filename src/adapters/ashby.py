"""Ashby public job board API.

Endpoint (per developers.ashbyhq.com/docs/public-job-posting-api):
  GET https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=false
Returns all listings + descriptions, no API key.

2026-12-08: this used POST before, and every Ashby board answered HTTP 401 from
GitHub's runners (401 = "API key missing" in Ashby's docs), i.e. the POST was
treated as the authenticated API. Switched to GET as documented.
"""
from __future__ import annotations

from typing import Iterable

from ..http_client import get_json
from ..models import Company, Job

API = "https://api.ashbyhq.com/posting-api/job-board/{slug}"


def fetch(company: Company) -> Iterable[Job]:
    data = get_json(API.format(slug=company.slug), params={"includeCompensation": "false"})
    for j in (data or {}).get("jobs", []):
        secondary = [s.get("location", "") for s in j.get("secondaryLocations", []) if s.get("location")]
        loc = ", ".join(x for x in [j.get("location", ""), *secondary] if x)
        yield Job(
            company=company.name,
            title=(j.get("title") or "").strip(),
            url=j.get("jobUrl") or j.get("applyUrl") or "",
            location=loc,
            description=j.get("descriptionPlain") or j.get("descriptionHtml") or "",
            posted_at=(j.get("publishedAt") or "")[:10],
            department=j.get("department", "") or j.get("team", "") or "",
            remote=bool(j.get("isRemote")) or "remote" in loc.lower(),
            source_id=str(j.get("id", "")),
        )
