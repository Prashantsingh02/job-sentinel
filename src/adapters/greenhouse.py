"""Greenhouse public job board API.

Endpoint: https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true
- Returns ALL open jobs in one response (no pagination) with full HTML content.
- 404 => wrong slug (surface loudly so config gets fixed).
"""
from __future__ import annotations

import html
from typing import Iterable

from ..http_client import get_json
from ..models import Company, Job

API = "https://boards-api.greenhouse.io/v1/boards/{slug}/jobs"


def fetch(company: Company) -> Iterable[Job]:
    data = get_json(API.format(slug=company.slug), params={"content": "true"})
    for j in data.get("jobs", []):
        loc = (j.get("location") or {}).get("name", "") or ""
        offices = ", ".join(o.get("name", "") for o in j.get("offices", []) if o.get("name"))
        depts = ", ".join(d.get("name", "") for d in j.get("departments", []) if d.get("name"))
        yield Job(
            company=company.name,
            title=(j.get("title") or "").strip(),   # "title": null must not abort the whole company
            url=j.get("absolute_url", ""),
            # dict.fromkeys keeps order and removes duplicates. The old code used a set,
            # whose order is random per run, so job IDs changed and alerts repeated (audit A4).
            location=", ".join(x for x in dict.fromkeys([loc, offices]) if x),
            # The API sends the HTML escaped ("&lt;li&gt;6+ years"): left like that, the tags stayed in the text and
            # the experience check missed bullets that start with the years (Suki, 2026-12-25).
            description=html.unescape(j.get("content") or ""),
            # first_published = when it went live; updated_at changes on every edit.
            posted_at=(j.get("first_published") or j.get("updated_at") or "")[:10],
            date_is_posting=bool(j.get("first_published")),   # updated_at never re-alerts
            department=depts,
            remote="remote" in loc.lower(),
            source_id=str(j.get("id", "")),
        )
