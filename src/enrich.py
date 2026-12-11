"""Fetch a job's own page when the job board gave too little text to judge it.

Some boards list jobs with a short summary or no description at all (Eightfold, Oracle,
Google/Apple snippets, Macquarie "Executive" roles). Such a job usually passes the
experience check as "unspecified" only because the text is missing. Before it is sent,
the bot opens the job page once, takes the posting text (schema.org JobPosting JSON-LD
when the page has it, else the page text), and judges the job again.

Added 2026-12-09 (Rajat): "unspecified experience, but the description says it".

robots.txt (owner rule: always respected; added 2026-12-10). Before opening a job page the bot
reads that site's robots.txt once per run and matches it with src/robots.py (RFC 9309, same
result on Python 3.11, 3.12 and 3.13; the group for "JobSentinel" if present, else "*"):
  * the page is Disallowed            -> not opened;
  * robots.txt missing (HTTP 4xx)     -> no rules: allowed;
  * robots.txt unreachable (5xx, 429, network or any other error) -> no rules: opened
    (owner decision 2026-12-10; RFC 9309 itself says "assume disallow" here);
  * a Crawl-delay up to MAX_CRAWL_DELAY seconds is waited out between pages on the same site;
    a longer one -> that site's pages are not opened (a 300 s delay x 10 pages would pass
    GitHub's 40-minute job limit, and the run would end with nothing sent).
A page that is not opened loses nothing: the job is still judged on the board's own text
(usually "unspecified" experience) and sent as before.
"""
from __future__ import annotations

import html
import json
import logging
import re
import threading
import time
from urllib.parse import urlsplit

from .http_client import HttpError, get_text
from .matcher import clean_text
from .models import Job
from .robots import Rules

log = logging.getLogger("enrich")

MAX_PER_COMPANY = 10          # job pages opened per company per run (politeness + run time)
MAX_TEXT = 20000
MAX_CRAWL_DELAY = 10.0        # seconds; a site asking for more is not opened at all
_LD_JSON = re.compile(r"""<script[^>]*type=["']application/ld\+json["'][^>]*>(.*?)</script>""", re.I | re.S)


def _job_postings(node):
    """Yield every JobPosting object inside a parsed JSON-LD value (lists and @graph included)."""
    if isinstance(node, list):
        for x in node:
            yield from _job_postings(x)
    elif isinstance(node, dict):
        kind = node.get("@type")
        kinds = kind if isinstance(kind, list) else [kind]
        if "JobPosting" in kinds:
            yield node
        if "@graph" in node:
            yield from _job_postings(node["@graph"])


def page_posting(page: str) -> tuple[str, str]:
    """Return (description text, datePosted) from a job page. JSON-LD first, page text otherwise."""
    for block in _LD_JSON.findall(page or ""):
        try:
            data = json.loads(html.unescape(block.strip()) if block.lstrip().startswith("&") else block.strip())
        except (ValueError, TypeError):
            continue
        for jp in _job_postings(data):
            parts = [jp.get(k) for k in ("description", "qualifications", "experienceRequirements",
                                          "responsibilities")]
            text = "\n".join(clean_text(html.unescape(p)) for p in parts if isinstance(p, str) and p)
            if text.strip():
                return text[:MAX_TEXT], str(jp.get("datePosted") or "")[:10]
    return clean_text(page or "")[:MAX_TEXT], ""


# robots.txt per site ("https://host"): its rules (empty = no rules).
_ROBOTS: dict[str, Rules] = {}
_robots_lock = threading.Lock()
_host_locks: dict[str, threading.Lock] = {}
_host_last: dict[str, float] = {}
_NO_ROBOTS = re.compile(r"\bHTTP 4\d\d \(permanent\)")   # http_client's wording for a 4xx answer


def _robots_for(url: str, fetch=None) -> Rules:
    """The site's robots.txt rules, read once per run. If robots.txt is missing OR can't be
    reached, there are no rules (owner decision 2026-12-10). `fetch` lets a reader use its own
    download function (default: this module's get_text)."""
    p = urlsplit(url)
    base = f"{p.scheme}://{p.netloc}"
    with _robots_lock:
        if base in _ROBOTS:
            return _ROBOTS[base]
    rules: Rules
    try:
        rules = Rules((fetch or get_text)(base + "/robots.txt"))
    except HttpError as e:
        if not _NO_ROBOTS.search(str(e)):
            log.info("robots.txt for %s unreachable (%s): treated as no rules", base, e)
        rules = Rules("")                     # missing (4xx) or unreachable: no rules
    except Exception as e:  # noqa: BLE001 — any other failure: no rules, never crash the scan
        log.info("robots.txt for %s failed (%s): treated as no rules", base, e)
        rules = Rules("")
    with _robots_lock:
        _ROBOTS[base] = rules
    return rules


def robots_allows(url: str, fetch=None) -> bool:
    """Owner rule (2026-12-10): the ONLY reason not to open a page is that the site's robots.txt
    exists and forbids it. Used by readers that open job pages themselves (Avature,
    SuccessFactors)."""
    return _robots_for(url, fetch).can_fetch("*", url)


def allowed(url: str) -> bool:
    """True if the site's robots.txt lets us open this URL and asks for no more than
    MAX_CRAWL_DELAY seconds between pages."""
    rules = _robots_for(url)
    if not rules.can_fetch("*", url):
        return False
    return float(rules.crawl_delay("*") or 0) <= MAX_CRAWL_DELAY


def _wait_crawl_delay(url: str) -> threading.Lock:
    """Lock for this host, after waiting out the site's Crawl-delay since its last job page."""
    host = urlsplit(url).netloc
    rules = _robots_for(url)
    delay = min(float(rules.crawl_delay("*") or 0), MAX_CRAWL_DELAY)
    with _robots_lock:
        lock = _host_locks.setdefault(host, threading.Lock())
    lock.acquire()
    wait = delay - (time.monotonic() - _host_last.get(host, 0.0))
    if wait > 0:
        time.sleep(wait)
    return lock


def add_detail(job: Job) -> bool:
    """Fill job.description (and posted_at, if missing) from the job's own page. True if text grew.
    The page is opened only if the site's robots.txt allows it."""
    if not allowed(job.url):
        log.info("%s: job page %s not opened (robots.txt or crawl delay)", job.company, job.url)
        return False
    lock = _wait_crawl_delay(job.url)
    try:
        page = get_text(job.url)
    except Exception as e:  # noqa: BLE001 — one unreadable page must never fail the company's scan
        log.info("%s: job page %s not fetched: %s", job.company, job.url, e)
        return False
    finally:
        _host_last[urlsplit(job.url).netloc] = time.monotonic()
        lock.release()
    text, posted = page_posting(page)
    if not job.posted_at and re.fullmatch(r"\d{4}-\d{2}-\d{2}", posted or ""):
        job.posted_at = posted
    if len(text) <= len(job.description or ""):
        return False
    old = (job.description or "").strip()
    job.description = text if not old or old in text else f"{old}\n{text}"
    return True
