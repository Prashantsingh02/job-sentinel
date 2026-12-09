"""SAP SuccessFactors careers sites ("Recruiting Marketing": ZF, Volvo Group, Alstom, TE...).

Built from real pages Prashant saved (jobs.zf.com, jobs.volvogroup.com, 2026-12-09):
  search: {sf_url}/search/?q={term}&locationsearch=India&startrow={K}
  rows:   <tr class="data-row"> ... <a href="/job/<Slug>/<id>/" class="jobTitle-link">Title</a>
          ... <span class="jobLocation"> Bangalore, IN, 562122 </span>
  total:  "Results <b>1 – 15</b> of <b>15</b>"; larger sets page with startrow (25 per page)
  detail: the /job/... page (server-rendered) for the description
The site applies the India filter (locationsearch). Search text also matches descriptions, so
non-security titles come back too; the matcher filters them.
Config: sf_url = the site root, e.g. https://jobs.zf.com
"""
from __future__ import annotations

import html as htmllib
import logging
import re
from typing import Iterable
from urllib.parse import urlencode, urljoin

from ..http_client import HttpError, get_text
from ..models import Company, Job
from .workday import INDIA_PLACE, worth_detail_fetch

log = logging.getLogger("ats.successfactors")

PAGE = 25
MAX_PAGES_PER_TERM = 6
MAX_DETAILS = 30
TERMS = ["security", "cyber", "SOC", "vulnerability"]
ROW = re.compile(r'<tr class="data-row[^"]*">(.*?)</tr>', re.S)
TITLE = re.compile(r'<a[^>]*href="(/job/[^"]+)"[^>]*class="jobTitle-link"[^>]*>(.*?)</a>'
                   r'|<a[^>]*class="jobTitle-link"[^>]*href="(/job/[^"]+)"[^>]*>(.*?)</a>', re.S)
LOC = re.compile(r'<span class="jobLocation">\s*([^<]*?)\s*</span>')
TOTAL = re.compile(r"of\s*<b>\s*([\d,.]+)\s*</b>", re.I)
JOB_ID = re.compile(r"/(\d{5,})/?$")
TAG = re.compile(r"<[^>]+>")


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", htmllib.unescape(TAG.sub(" ", s or ""))).strip()


def parse_rows(page: str, base: str) -> list[dict]:
    out, seen = [], set()
    for row in ROW.findall(page):
        m = TITLE.search(row)
        if not m:
            continue
        href = m.group(1) or m.group(3)
        title = _clean(m.group(2) or m.group(4))
        idm = JOB_ID.search(htmllib.unescape(href))
        jid = idm.group(1) if idm else href
        if jid in seen:
            continue
        seen.add(jid)
        locs = [_clean(x) for x in LOC.findall(row) if _clean(x)]
        out.append({"id": jid, "title": title, "url": urljoin(base + "/", htmllib.unescape(href).lstrip("/")),
                    "location": locs[0] if locs else ""})
    return out


def _total(page: str) -> int | None:
    m = TOTAL.search(page)
    try:
        return int(m.group(1).replace(",", "").replace(".", "")) if m else None
    except ValueError:
        return None


def fetch(company: Company) -> Iterable[Job]:
    base = (company.sf_url or "").rstrip("/")
    if not base:
        raise HttpError(f"{company.name}: sf_url is required")
    seen: set[str] = set()
    details = 0
    for term in TERMS:
        for p in range(MAX_PAGES_PER_TERM):
            url = f"{base}/search/?{urlencode({'q': term, 'locationsearch': 'India', 'startrow': p * PAGE})}"
            try:
                page = get_text(url)
            except HttpError:
                if term == TERMS[0] and p == 0:
                    raise
                break
            rows = parse_rows(page, base)
            if not rows and term == TERMS[0] and p == 0 and "jobTitle-link" not in page and "data-row" not in page:
                raise HttpError(f"{company.name}: no SuccessFactors job list on {base}/search/ (layout not recognised)")
            new = [r for r in rows if r["id"] not in seen]
            if not new:
                break
            for r in new:
                seen.add(r["id"])
                desc = ""
                if worth_detail_fetch(r["title"], r["location"] or "India") and details < MAX_DETAILS:
                    details += 1
                    try:
                        desc = _clean(get_text(r["url"]))[:20000]
                    except HttpError as e:
                        log.warning("%s: detail %s failed: %s", company.name, r["id"], e)
                loc = r["location"]
                if loc and not INDIA_PLACE.search(loc) and ", IN" in loc:
                    loc += " (India)"             # "Bangalore, IN, 562122" style: city + country code
                yield Job(company=company.name, title=r["title"], url=r["url"], location=loc or "India",
                          description=desc, posted_at="", remote="remote" in loc.lower(), source_id=r["id"])
            total = _total(page)
            if total is not None and (p + 1) * PAGE >= total:
                break
