"""Avature careers sites (Siemens, IBM, MetLife, Macquarie, BNP Paribas...).

Avature builds search results on the server, so plain HTML is readable (checked on
jobs.siemens.com 2026-12-09):
  search:  {avature_url}?search=security&listFilterMode=1&folderRecordsPerPage=N&folderOffset=K
  results: links  .../JobDetail/<id>  or  .../JobDetail/<Title-Slug>/<id>  with the title as link text
           and the location as text right after it ("Bengaluru, Karnataka, India", "Multiple Locations")
  detail:  the JobDetail page (description text)
Config: avature_url = the site's SearchJobs address, e.g. https://jobs.siemens.com/en_US/externaljobs/SearchJobs/
Only jobs whose listed location is in India (or "Multiple Locations", checked on the detail page)
are kept; details are opened for at most MAX_DETAILS per company per run.
"""
from __future__ import annotations

import html as htmllib
import logging
import re
from typing import Iterable
from urllib.parse import urlencode, urljoin

from ..enrich import robots_allows
from ..http_client import HttpError, get_text
from ..matcher import clean_text
from ..models import Company, Job

# Descriptions keep their line breaks (clean_text): flattening them into one line made the
# experience check read the whole posting as one sentence (2026-12 audit).
from .workday import INDIA_PLACE, worth_detail_fetch

log = logging.getLogger("ats.avature")

PAGE = 50                  # asked for; sites may ignore it (Siemens always returns 6 per page)
MAX_PAGES_PER_TERM = 10    # searches are "<term> India": India jobs rank first (Siemens 2026-12-09)
MAX_DETAILS = 100          # Deloitte had 29 security-titled India jobs on 2026-12-26; past the limit a job passes with no experience check
TERMS = ["security", "cyber", "SOC", "vulnerability", "SASE"]
LINK = re.compile(r"""<a\b[^>]*href=["']([^"']*/JobDetail[/?][^"']*?)["'][^>]*>(.*?)</a>""", re.I | re.S)
TAG = re.compile(r"<[^>]+>")
JOB_ID = re.compile(r"/JobDetail(?:/(?:[^/?#]*/)?(\d+)|\?(?:[^\"'#]*&(?:amp;)?)?jobId=(\d+))")   # .../JobDetail/<id> or JobDetail?jobId=<id> (Macquarie)
UNCLEAR = re.compile(r"multiple locations|various locations|\d+ locations", re.I)


def _jid(m) -> str:
    return m.group(1) or m.group(2) if m else ""


def _text(fragment: str) -> str:
    return re.sub(r"\s+", " ", htmllib.unescape(TAG.sub(" ", fragment))).strip()


def parse_results(page: str, base: str) -> list[dict]:
    """Jobs on one results page: id, url, title, location (text between this job's link and the next job)."""
    hits = list(LINK.finditer(page))
    jobs, seen = [], set()
    for i, m in enumerate(hits):
        idm = JOB_ID.search(m.group(1))
        if not idm or _jid(idm) in seen:
            continue
        title = _text(m.group(2))
        if not title or title.lower() in ("apply", "apply now", "view job", "read more", "learn more"):
            continue
        seen.add(_jid(idm))
        nxt = len(page)
        for h in hits[i + 1:]:
            other = JOB_ID.search(h.group(1))
            if other and _jid(other) != _jid(idm):     # next DIFFERENT job (skip its own "Apply" link)
                nxt = h.start()
                break
        after = _text(page[m.end():min(nxt, m.end() + 20000)])
        loc = re.split(r"\bJob ID\b|\u2022", after)[0]          # "Den Haag , Zuid-Holland , Netherlands" | stop at "Job ID" / bullet
        loc = re.sub(r"\s+,", ",", loc).strip(" ,")
        loc, posted = _tidy_location(loc)
        jobs.append({"id": _jid(idm), "url": urljoin(base, htmllib.unescape(m.group(1))), "title": title,
                     "location": loc[:300], "posted": posted})
    return jobs


_ROW_ID = re.compile(r"^\s*(?:Job\s+)?ID\s*:?\s*\d+\s*", re.I)
_ROW_DATE = re.compile(r"\b(\d{1,2})\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+(\d{4})\b", re.I)
_ROW_BUTTONS = re.compile(r"\s*\b(?:View details|Apply(?: now)?|Save job)\b.*$", re.I)
_MONTHS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}


def _tidy_location(loc: str) -> tuple[str, str]:
    """Macquarie rows read "ID 23358 Hyderabad Office 18 Aug 2026 Technology - Security View details Apply".
    Return ("Hyderabad Office", "2026-08-18"). Rows without that shape (Siemens) are returned unchanged."""
    loc = _ROW_ID.sub("", loc)
    posted = ""
    d = _ROW_DATE.search(loc)
    if d:
        posted = f"{int(d.group(3)):04d}-{_MONTHS[d.group(2)[:3].lower()]:02d}-{int(d.group(1)):02d}"
        loc = loc[:d.start()]                    # after the date: department and buttons
    loc = _ROW_BUTTONS.sub("", loc)
    return loc.strip(" ,|-"), posted


def _search_url(company: Company, term: str, offset: int, with_india: bool = True) -> str:
    base = company.avature_url
    q = {"search": f"{term} India" if with_india else term, "listFilterMode": 1,
         "folderRecordsPerPage": PAGE, "folderOffset": offset,
         "jobRecordsPerPage": PAGE, "jobOffset": offset}      # Macquarie's Avature uses jobOffset/jobRecordsPerPage
    return base + ("&" if "?" in base else "?") + urlencode(q)


def _india_or_unclear(loc: str) -> bool:
    return bool(INDIA_PLACE.search(loc) or UNCLEAR.search(loc))


def fetch(company: Company) -> Iterable[Job]:
    if not company.avature_url:
        raise HttpError(f"{company.name}: avature_url is required")
    seen: set[str] = set()
    details = 0
    india = 0
    for with_india in (True, False):
      if with_india is False and seen:
          break                                # "<term> India" worked: no plain pass needed
      # MetLife 2026-12-09: "<term> India" found nothing although plain "security" listed an India job
      for term in TERMS:
        offset = 0
        for p in range(MAX_PAGES_PER_TERM):
            try:
                page = get_text(_search_url(company, term, offset, with_india))
            except HttpError:
                if term == TERMS[0] and p == 0 and with_india:
                    raise                       # the site itself doesn't answer: report it
                break
            rows = parse_results(page, company.avature_url)
            new = [r for r in rows if r["id"] not in seen]
            from . import note_listed
            note_listed(company, len(seen) + len(new))
            if not new:
                break
            offset += len(rows)              # real page size, whatever the site returns
            for r in new:
                seen.add(r["id"])
                loc = r["location"]
                if not _india_or_unclear(loc):
                    continue                    # listed outside India: never a match
                desc = ""
                if worth_detail_fetch(r["title"], loc if INDIA_PLACE.search(loc) else "India") and details < MAX_DETAILS:
                    details += 1
                    if not robots_allows(r["url"], lambda u: get_text(u)):
                        log.info("%s: Avature detail %s not opened (robots.txt)", company.name, r["id"])
                    else:
                        try:
                            desc = clean_text(get_text(r["url"]))[:20000]
                        except HttpError as e:
                            log.warning("%s: Avature detail %s failed: %s", company.name, r["id"], e)
                    if UNCLEAR.search(loc) and not INDIA_PLACE.search(loc):
                        m = INDIA_PLACE.search(desc)
                        if not m:
                            continue            # "Multiple Locations", none of them in India
                        loc = f"{loc} (incl. India)"
                elif not INDIA_PLACE.search(loc):
                    continue
                india += 1
                yield Job(company=company.name, title=r["title"], url=r["url"], location=loc,
                          description=desc, posted_at=r.get("posted", ""), remote="remote" in loc.lower(),
                          source_id=r["id"])
    log.info("%s: Avature listed %d job(s), %d in India", company.name, len(seen), india)
    if not seen:
        raise HttpError(f"{company.name}: no jobs could be read from {company.avature_url} (page layout not recognised)")
