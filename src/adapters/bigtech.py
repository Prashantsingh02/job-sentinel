"""Google and Apple careers sites (own systems). Both built from real pages Prashant saved (2026-12-09).

GOOGLE  https://www.google.com/about/careers/applications/jobs/results/?location=India&q={term}&page={N}
  Server-rendered, 20 jobs per page: <li class="lLd3Je" ssk='18:<id>'> ... <h3 class="QJPWVe">Title</h3>
  ... <span class="r0wTof">Hyderabad, Telangana, India</span> ... minimum qualifications text
  ... link jobs/results/<id>-<slug>. The class names are Google's machine-made ones and can change:
  if no job is found on the first page the reader reports an error instead of a silent 0.

APPLE   https://jobs.apple.com/en-in/search?search={term}&location=india-INDC&page={N}
  The page embeds its data: window.__staticRouterHydrationData = JSON.parse("...") with
  loaderData.search.searchResults (20 per page: positionId, postingTitle, locations[{name}],
  postDateInGMT, transformedPostingTitle, jobSummary) and loaderData.search.totalRecords.
  Job page: https://jobs.apple.com/en-in/details/<positionId>/<transformedPostingTitle>
"""
from __future__ import annotations

import html as htmllib
import json
import logging
import re
from typing import Iterable
from urllib.parse import urlencode

from ..http_client import HttpError, get_text
from ..models import Company, Job
from .. import search_profile

log = logging.getLogger("ats.bigtech")
TERMS = ["security", "cyber", "SOC", "vulnerability"]
MAX_PAGES = 5
TAG = re.compile(r"<[^>]+>")


def _text(s: str) -> str:
    return re.sub(r"\s+", " ", htmllib.unescape(TAG.sub(" ", s or ""))).strip()


# ---------------- Google ----------------
G_BASE = "https://www.google.com/about/careers/applications/jobs/results/"
G_ITEM = re.compile(r"<li class=\"lLd3Je\"[^>]*ssk='\d+:(\d+)'")
G_TITLE = re.compile(r"<h3[^>]*>(.*?)</h3>", re.S)
G_LOC = re.compile(r'<span class="r0wTof[^"]*">([^<]*)</span>')
G_LINK = re.compile(r"jobs/results/(\d{8,})-([a-z0-9-]+)")


def parse_google(page: str) -> list[dict]:
    page = re.sub(r"<style.*?</style>", "", page, flags=re.S)
    starts = [(m.start(), m.group(1)) for m in G_ITEM.finditer(page)]
    out = []
    for n, (pos, jid) in enumerate(starts):
        seg = page[pos:starts[n + 1][0] if n + 1 < len(starts) else len(page)]
        t = G_TITLE.search(seg)
        locs = list(dict.fromkeys(_text(x) for x in G_LOC.findall(seg) if _text(x)))
        slug = next((s for i, s in G_LINK.findall(seg) if i == jid), "")
        out.append({"id": jid, "title": _text(t.group(1)) if t else "", "location": " | ".join(locs),
                    "url": f"{G_BASE}{jid}-{slug}" if slug else f"{G_BASE}{jid}", "text": _text(seg)[:6000]})
    return out


def fetch_google(company: Company) -> Iterable[Job]:
    seen: set[str] = set()
    for term in (terms := search_profile.terms(TERMS)):   # profile words (settings.yaml) or built-in
        for page in range(1, MAX_PAGES + 1):
            q = {"location": "India", "q": term}
            if page > 1:
                q["page"] = page
            html = get_text(f"{G_BASE}?{urlencode(q)}")
            rows = parse_google(html)
            if not rows:
                if term == terms[0] and page == 1:
                    raise HttpError(f"{company.name}: no jobs found in Google's results page (layout may have changed)")
                break
            new = [r for r in rows if r["id"] not in seen]
            if not new:
                break
            for r in new:
                seen.add(r["id"])
                yield Job(company=company.name, title=r["title"], url=r["url"], location=r["location"] or "India",
                          description=r["text"], posted_at="", remote="remote" in r["location"].lower(), source_id=r["id"])
            if f"page={page + 1}" not in html:
                break


# ---------------- Apple ----------------
A_DATA = re.compile(r'window\.__staticRouterHydrationData\s*=\s*JSON\.parse\("(.*?)"\);', re.S)


def parse_apple(page: str) -> tuple[list[dict], int]:
    m = A_DATA.search(page)
    if not m:
        return [], 0
    data = json.loads(json.loads('"' + m.group(1) + '"'))       # JS string literal -> JSON text -> object
    search = ((data.get("loaderData") or {}).get("search")) or {}
    return search.get("searchResults") or [], int(search.get("totalRecords") or 0)


def fetch_apple(company: Company) -> Iterable[Job]:
    seen: set[str] = set()
    for term in (terms := search_profile.terms(TERMS)):   # profile words (settings.yaml) or built-in
        for page in range(1, MAX_PAGES + 1):
            q = {"search": term, "location": "india-INDC"}
            if page > 1:
                q["page"] = page
            rows, total = parse_apple(get_text(f"https://jobs.apple.com/en-in/search?{urlencode(q)}"))
            if not rows:
                if term == terms[0] and page == 1 and total == 0:
                    raise HttpError(f"{company.name}: no job data found in Apple's search page (layout may have changed)")
                break
            for r in rows:
                pid = str(r.get("positionId") or r.get("id") or "")
                if not pid or pid in seen:
                    continue
                seen.add(pid)
                locs = [l.get("name", "") for l in r.get("locations") or [] if isinstance(l, dict)]
                loc = ", ".join(x for x in locs if x) + ", India"
                yield Job(company=company.name, title=(r.get("postingTitle") or "").strip(),
                          url=f"https://jobs.apple.com/en-in/details/{pid}/{r.get('transformedPostingTitle') or ''}".rstrip("/"),
                          location=loc, description=str(r.get("jobSummary") or ""),
                          posted_at=str(r.get("postDateInGMT") or r.get("postingDate") or "")[:10],
                          remote=bool(r.get("homeOffice")), source_id=pid)
            if page * 20 >= total:
                break
