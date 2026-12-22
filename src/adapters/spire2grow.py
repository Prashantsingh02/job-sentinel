"""Spire2Grow careers sites (Myntra, Tata Communications).

Built 2026-12-22 from the request and reply Prashant captured in his Chrome (described, not saved
raw: check against a saved reply before relying on field details).

  GET https://io.spire2grow.com/ies/v1/p/requisition/_search
        ?page=N&size=100&selectedSortOrder=desc&selectedSortField=postedOn
  headers: Content-Type: application/json, language: en, WorkspaceId: <id>,
           workflowId: WFU_<epoch ms>000          (POST answers 405)
  reply: {"entities": [...], "total": N}; each entity has displayId, jobTitle,
         jobLocation[].fqLocationName, jobPosting.startDate (epoch ms)
  job link: per company, e.g. https://jobs.myntra.com/jobs/<displayId>

Config (companies.yaml), one `spire2grow:` block:
  spire2grow: {workspace: MYNTRA-93as3, link: "https://jobs.myntra.com/jobs/{id}"}
No India filter in the request: these are India-based companies, and the matcher's location rule
judges every job's location.
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from typing import Iterable

from ..http_client import get_json
from ..models import Company, Job

log = logging.getLogger("ats.spire2grow")

API = "https://io.spire2grow.com/ies/v1/p/requisition/_search"
PAGE = 100
MAX_PAGES = 10


def _cfg(company: Company) -> dict:
    c = dict(company.spire2grow or {})
    if not c.get("workspace") or "{id}" not in str(c.get("link", "")):
        raise ValueError(f"{company.name}: spire2grow needs workspace and a link containing {{id}}")
    return c


def headers(workspace: str) -> dict:
    return {"Content-Type": "application/json", "language": "en", "WorkspaceId": workspace,
            "workflowId": f"WFU_{int(time.time() * 1000)}000"}


def _date(ms) -> str:
    try:
        return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).date().isoformat()
    except (TypeError, ValueError, OSError, OverflowError):
        return ""


def fetch(company: Company) -> Iterable[Job]:
    c = _cfg(company)
    seen, fetched = set(), 0
    for page in range(1, MAX_PAGES + 1):
        data = get_json(API, params={"page": page, "size": PAGE, "selectedSortOrder": "desc",
                                     "selectedSortField": "postedOn"}, headers=headers(c["workspace"]))
        if not isinstance(data, dict) or "entities" not in data:
            raise ValueError(f"{company.name}: Spire2Grow reply has no entities (workspace or reply format changed?)")
        items = data.get("entities") or []
        total = int(data.get("total") or 0)
        if not items:
            break
        from . import note_listed
        note_listed(company, total or len(items))
        fetched += len(items)
        for e in items:
            jid = str(e.get("displayId") or "").strip()
            title = str(e.get("jobTitle") or "").strip()
            if not jid or not title or jid in seen:
                continue
            seen.add(jid)
            locs = [str(l.get("fqLocationName") or "").strip() for l in (e.get("jobLocation") or [])
                    if isinstance(l, dict)]
            loc = "; ".join(dict.fromkeys(x for x in locs if x))
            yield Job(company=company.name, title=title, url=c["link"].format(id=jid), location=loc,
                      posted_at=_date((e.get("jobPosting") or {}).get("startDate")),
                      remote="remote" in loc.lower(), source_id=jid)
        if total and fetched >= total:      # by what came back: a short page loses nothing
            break
    else:
        log.warning("%s: Spire2Grow stopped after %d pages", company.name, MAX_PAGES)
