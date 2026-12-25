"""Jobvite careers pages (Varonis, and the other list layouts companies choose).

Built from the real pages opened on 2026-12-25 (trimmed copies in tests/fixtures/jobvite_*.html):
  list:  GET https://jobs.jobvite.com/{slug}/search?q=&p={0,1,..}   50 rows a page, "Showing 1-30 of 30"
  row:   <a href="/{slug}/job/{id}"> + jv-job-list-name + jv-job-list-location: <span>category</span> <span>place</span>;
         a job in several places shows only "2 Locations"
  Other layouts, from the real pages of 2026-12-25 (jobvite_{forescout,aryaka,exabeam}_search.html); the count
  there is "1-24 of 24" without "Showing":
    table:      <td jv-job-list-name><a href>title</a></td> <td jv-job-list-location>place</td>   (Forescout)
    plain:      like Varonis, but the place has no <span>                                         (Aryaka)
    two boxes:  category and place each in their own jv-job-list-location, the place last         (Exabeam)
  job:   GET https://jobs.jobvite.com/{slug}/job/{id}: jv-job-detail-meta (category | place | place...) and
         jv-job-detail-description. A closed job redirects to the list, which has neither.
No dates anywhere. The job's page is opened only when title and place could match (max MAX_DETAILS a run),
through the sitemap reader's polite getter (robots.txt, gap between requests).
Config: slug, e.g. varonis.
"""
from __future__ import annotations

import html
import logging
import re
from typing import Iterable

from ..http_client import HttpError, get_text
from ..matcher import DEFAULT_EXCLUDE_TITLE_PATTERNS, clean_text, location_ok
from ..models import Company, Job
from .sitemap import _polite_get

log = logging.getLogger("ats.jobvite")

HOST = "https://jobs.jobvite.com"
MAX_PAGES = 20
MAX_DETAILS = 25
_NOISE = re.compile(r"<(script|style)\b.*?</\1>", re.S | re.I)
_TOTAL = re.compile(r'(?:Showing\s+|jv-pagination-text"[^>]*>\s*)\d+\s*-\s*\d+\s+of\s+([\d,]+)')
_ROW = re.compile(r'<a\s[^>]*href="(/[^"/]+/job/([A-Za-z0-9]+))[^"]*"[^>]*>(.*?)</a>', re.S)
_NAME = re.compile(r'jv-job-list-name"[^>]*>(.*?)</div>', re.S)
_PLACE = re.compile(r'jv-job-list-location"[^>]*>(.*)', re.S)   # last in the row; "2 Locations" has a <div> inside
_TABLE_ROW = re.compile(r'jv-job-list-name"[^>]*>\s*<a\s[^>]*href="(/[^"/]+/job/([A-Za-z0-9]+))[^"]*"[^>]*>(.*?)</a>\s*</td>'
                        r'\s*<td[^>]*jv-job-list-location"[^>]*>(.*?)</td>', re.S)
_SPAN = re.compile(r"<span[^>]*>(.*?)</span>", re.S)
_META = re.compile(r'<p class="jv-job-detail-meta">(.*?)</p>', re.S)
_SEPARATOR = re.compile(r"""<span class=["']jv-inline-separator["']>\s*</span>""")
_BODY = re.compile(r'<div class="jv-job-detail-description"[^>]*>(.*?)(?:<div class="jv-job-detail-bottom-actions"|</article>)', re.S)
_SEVERAL = re.compile(r"^\d+\s+locations?$", re.I)
_EXCLUDED = [re.compile(p, re.I) for p in DEFAULT_EXCLUDE_TITLE_PATTERNS]


def _text(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def _place(s: str) -> str:
    """"India, India" -> "India"; "Krakow , Poland" -> "Krakow, Poland"."""
    return ", ".join(dict.fromkeys(p.strip() for p in _text(s).split(",") if p.strip()))


def parse_list(page: str) -> tuple[int, list[dict]]:
    page = _NOISE.sub("", page)
    total = _TOTAL.search(page)
    if not total:
        raise HttpError("no 'x-y of z' count in the Jobvite list (layout changed or wrong slug)")
    rows = []
    for path, jid, body in _ROW.findall(page):
        name, place = _NAME.search(body), _PLACE.search(body)
        if not name:
            continue
        parts = _SPAN.findall(place.group(1)) if place else []
        if place and not parts:                           # no <span>: one box per value, the place last
            parts = [re.sub(r"^[^<>]*>", "", p) for p in re.split(r'<div[^>]*jv-job-list-location"', place.group(0))]
        rows.append({"id": jid, "url": HOST + path, "title": _text(name.group(1)),
                     "department": _text(parts[0]) if len(parts) > 1 else "",
                     "location": _place(parts[-1]) if parts else ""})
    rows += [{"id": jid, "url": HOST + path, "title": _text(title), "department": "", "location": _place(place)}
             for path, jid, title, place in _TABLE_ROW.findall(page)]
    return int(total.group(1).replace(",", "")), rows


def parse_job(page: str) -> dict | None:
    """{"location", "description"} of a job page, or None when the job is closed (the list came back).
    Neither a job nor the list: HttpError (layout changed)."""
    page = _NOISE.sub("", page)
    meta, body = _META.search(page), _BODY.search(page)
    if not body:
        if "jv-job-list-name" in page:
            return None
        raise HttpError("no job text on the Jobvite job page (layout changed)")
    parts = _SEPARATOR.split(meta.group(1)) if meta else []
    return {"location": "; ".join(p for p in map(_place, parts[1:]) if p),   # parts[0] = category
            "description": clean_text(body.group(1))}


def _worth_opening(job: Job) -> bool:
    if any(p.search(job.title) for p in _EXCLUDED):
        return False
    return not job.location or bool(_SEVERAL.match(job.location)) or location_ok(job)[0]


def fetch(company: Company) -> Iterable[Job]:
    seen: set[str] = set()
    details = 0
    unread: list[str] = []      # "2 Locations" jobs whose real places could not be read
    for page_no in range(MAX_PAGES):
        total, rows = parse_list(get_text(f"{HOST}/{company.slug}/search?q=&p={page_no}", max_429_retries=1))
        if not rows and len(seen) < total:
            raise HttpError(f"{company.name}: Jobvite says {total} jobs but only {len(seen)} could be read")
        for r in rows:
            if r["id"] in seen:
                continue
            seen.add(r["id"])
            job = Job(company=company.name, title=r["title"], url=r["url"], location=r["location"],
                      department=r["department"], remote="remote" in r["location"].lower(), source_id=r["id"])
            if details < MAX_DETAILS and _worth_opening(job):
                details += 1
                try:
                    page = _polite_get(r["url"])          # None: robots.txt says no
                    info = parse_job(page) if page else {}
                except HttpError as e:
                    log.warning("%s: job page failed %s: %s", company.name, r["url"], e)
                    info = {}
                    if _SEVERAL.match(job.location):
                        unread.append(job.title)
                if info is None:
                    continue                              # closed since the list was made
                if info:
                    job.description = info["description"]
                    job.location = info["location"] or job.location
                    job.remote = "remote" in job.location.lower()
            yield job
        if len(seen) >= total:
            break
    else:
        log.warning("%s: stopped after %d Jobvite pages", company.name, MAX_PAGES)
    if unread:   # raised last, so the jobs above are still used and the run's health shows the failure
        raise HttpError(f"{company.name}: places of {len(unread)} job(s) could not be read: {', '.join(unread[:3])}")
