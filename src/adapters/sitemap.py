"""Company-branded careers sites that publish their jobs in a sitemap.xml.

Used for companies whose Workday board rate-limits GitHub's servers but whose own
careers site (WordPress, Radancy, custom...) lists every job URL in a sitemap.

Config (companies.yaml):
  ats: sitemap
  job_data_url: https://microsites.dejobs.org/cummins-jobs/data/{id}.json   (optional, DirectEmployers ".jobs" sites: their job
               pages are filled in by JavaScript, the text is in this file; {id} = the pattern's (?P<id>...) group)
  job_text_pattern: regex   (optional, sites whose JSON-LD has only a teaser of the text, e.g. Dassault Systemes: every
               match in the page's HTML, tags removed, is the job's text)
  country: in        (optional: the site lists India jobs only, so a job without a place counts as India)
  sitemap_url: https://careers.example.com/jobs-sitemap.xml   (a urlset or a sitemapindex)
  job_url_pattern: regex that matches job URLs only; may capture (?P<title>...) and (?P<city>...)

How it works (polite by design):
1. GET the sitemap (follows a sitemapindex one level, max 10 child sitemaps).
2. Keep URLs matching job_url_pattern. Title/city come from the URL slug; posted date
   from <lastmod> if present.
3. Open a job page ONLY if the title could match (security-ish, not excluded) and the city
   (if the URL has one) passes the India/remote policy. At most MAX_DETAILS pages per run.
4. Each site's robots.txt is honored: disallowed pages are skipped and its Crawl-delay is
   respected (default 3s between page requests to the same site).
5. From a job page: schema.org JobPosting JSON-LD if present, else <title>/meta + page text.
"""
from __future__ import annotations

import html
import json
import logging
import re
import threading
import time
import xml.etree.ElementTree as ET
from typing import Iterable
from urllib.parse import unquote, urlsplit

from ..http_client import HttpError, get_text
from ..matcher import clean_text
from ..robots import Rules
from ..models import Company, Job
from .workday import worth_detail_fetch

log = logging.getLogger("ats.sitemap")

MAX_CHILD_SITEMAPS = 10
MAX_DETAILS = 25
DEFAULT_DELAY = 3.0
MAX_CRAWL_DELAY = 30.0   # a site asking for longer: its pages are skipped (jobs kept from the URL)
_NS = re.compile(r"^\{[^}]+\}")
_host_locks: dict[str, threading.Lock] = {}
_host_last: dict[str, float] = {}
_robots: dict[str, Rules | None] = {}
_guard = threading.Lock()


def _tag(el) -> str:
    return _NS.sub("", el.tag)


def parse_sitemap(xml_text: str) -> tuple[list[tuple[str, str]], list[str]]:
    """Return ([(url, lastmod)], [child sitemap urls])."""
    if isinstance(xml_text, str):
        xml_text = xml_text.lstrip("\ufeff").lstrip("\u00ef\u00bb\u00bf").lstrip().encode("utf-8")
    root = ET.fromstring(xml_text)
    urls, children = [], []
    for node in root:
        loc = next((c.text.strip() for c in node if _tag(c) == "loc" and c.text), "")
        lastmod = next((c.text.strip() for c in node if _tag(c) == "lastmod" and c.text), "")
        if not loc:
            continue
        (children if _tag(root) == "sitemapindex" else urls).append(loc if _tag(root) == "sitemapindex" else (loc, lastmod))
    return urls, children


def slug_to_text(slug: str) -> str:
    # Decode first (L'Oreal links carry percent-encoded titles, "%E7%BE%8E..."): title-casing the raw
    # slug turned "%E7%BE" into "%E7%Be" and the title could never match (2026-12-23).
    s = re.sub(r"[-_]+", " ", unquote(slug or "")).strip()
    s = re.sub(r"\s+\d+$", "", s)          # WordPress duplicate suffix: "...-consultant-2"
    return s.title()


def _robots_for(url: str) -> Rules | None:
    p = urlsplit(url)
    base = f"{p.scheme}://{p.netloc}"
    with _guard:
        if base in _robots:
            return _robots[base]
    # src/robots.py, not urllib.robotparser: on Python 3.11/3.12 that ignores wildcards and
    # longest-match, so disallowed pages were opened (review 2026-12-10).
    rp: Rules | None
    try:
        rp = Rules(get_text(base + "/robots.txt", max_429_retries=1))
    except Exception:  # noqa: BLE001 — no robots.txt = no extra rules (owner decision 2026-12-10)
        rp = None
    with _guard:
        _robots[base] = rp
    return rp


def _polite_get(url: str) -> str | None:
    """GET a job page honoring robots.txt Disallow + Crawl-delay. None if disallowed."""
    rp = _robots_for(url)
    if rp is not None and not rp.can_fetch("*", url):
        log.info("robots.txt disallows %s, skipped", url)
        return None
    delay = DEFAULT_DELAY
    if rp is not None:
        cd = rp.crawl_delay("*")
        if cd:
            if not cd <= MAX_CRAWL_DELAY:    # also catches inf / huge values (review 2026-12-10)
                log.info("Crawl-delay %s s on %s is too long, page skipped (job kept from its URL)", cd, url)
                return None
            delay = max(delay, float(cd))
    host = urlsplit(url).netloc
    with _guard:
        lock = _host_locks.setdefault(host, threading.Lock())
    with lock:
        wait = delay - (time.monotonic() - _host_last.get(host, 0.0))
        if wait > 0:
            time.sleep(wait)
        try:
            return get_text(url, max_429_retries=1)
        finally:
            _host_last[host] = time.monotonic()


def _jobposting(obj):
    if isinstance(obj, list):
        for o in obj:
            hit = _jobposting(o)
            if hit:
                return hit
    elif isinstance(obj, dict):
        t = obj.get("@type")
        if t == "JobPosting" or (isinstance(t, list) and "JobPosting" in t):
            return obj
        if "@graph" in obj:
            return _jobposting(obj["@graph"])
    return None


def _real_date(value) -> str:
    """"2026-12-11", or "" for anything else: D. E. Shaw writes the day the page was opened ("Fri Dec 25 2026 ...")."""
    day = str(value or "")[:10]
    return day if re.fullmatch(r"\d{4}-\d\d-\d\d", day) else ""


def parse_job_page(page: str) -> dict:
    """Extract title / location / remote / description / datePosted from a job page."""
    out = {"title": "", "location": "", "remote": False, "description": "", "posted": ""}
    for m in re.finditer(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', page, re.S | re.I):
        try:
            jp = _jobposting(json.loads(m.group(1).strip()))
        except ValueError:
            continue
        if not jp:
            continue
        out["title"] = html.unescape(str(jp.get("title") or ""))
        # "skills" can hold the experience asked for (D. E. Shaw: "at least 5 years ...")
        out["description"] = "\n".join(str(jp[k]) for k in ("description", "skills") if jp.get(k))
        out["posted"] = _real_date(jp.get("datePosted"))
        out["remote"] = "TELECOMMUTE" in json.dumps(jp.get("jobLocationType") or "").upper()
        locs = jp.get("jobLocation") or []
        locs = locs if isinstance(locs, list) else [locs]
        parts = []
        for loc in locs:
            a = (loc or {}).get("address") or {}
            if isinstance(a, dict):
                c = a.get("addressCountry")
                c = c.get("name") if isinstance(c, dict) else c
                if str(c or "").strip().upper() == "IN":
                    c = "India"     # ISO code (Exaforce, 2026-12-25): bare "IN" is not read as India, so its jobs were dropped
                parts.append(", ".join(x for x in (a.get("addressLocality"), a.get("addressRegion"), c) if x))
        out["location"] = "; ".join(p for p in parts if p)
        return out
    t = re.search(r'<meta[^>]+property="og:title"[^>]+content="([^"]*)"', page, re.I) or \
        re.search(r"<title[^>]*>(.*?)</title>", page, re.S | re.I)
    out["title"] = html.unescape(t.group(1).strip()).split(" | ")[0].strip() if t else ""
    body = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", page, flags=re.S | re.I)
    out["description"] = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body))[:20000]
    return out


def parse_job_data(text: str) -> dict:
    """The same fields from a DirectEmployers job file (real files of Cummins and Pearson, 2026-12-25)."""
    d = json.loads(text)
    place = ", ".join(x for x in (d.get("city"), d.get("state"), d.get("country")) if x and x != "None")
    return {"title": str(d.get("title") or ""), "location": place, "remote": False,
            "description": str(d.get("description") or ""), "posted": _real_date(d.get("date_new"))}


def list_job_urls(company: Company) -> list[tuple[str, str, dict]]:
    """[(url, lastmod, groupdict)] for every job URL in the company's sitemap(s)."""
    if not company.sitemap_url or not company.job_url_pattern:
        raise ValueError(f"{company.name}: sitemap_url and job_url_pattern are required")
    pat = re.compile(company.job_url_pattern)
    if company.job_data_url and "id" not in pat.groupindex:
        raise ValueError(f"{company.name}: job_data_url needs a (?P<id>...) group in job_url_pattern")
    urls, children = parse_sitemap(get_text(company.sitemap_url, max_429_retries=1))
    for child in children[:MAX_CHILD_SITEMAPS]:
        try:
            more, _ = parse_sitemap(get_text(child, max_429_retries=1))
            urls += more
        except (HttpError, ET.ParseError) as e:
            log.warning("%s: child sitemap %s failed: %s", company.name, child, e)
    out = []
    for url, lastmod in dict.fromkeys(urls):
        m = pat.search(url)
        if m:
            out.append((url, lastmod, m.groupdict()))
    return out


def fetch(company: Company) -> Iterable[Job]:
    details = 0
    india_only = "India" if company.country == "in" else ""     # an India-only site that names no place (D. E. Shaw)
    for url, lastmod, g in list_job_urls(company):
        title = slug_to_text(g.get("title") or url.rstrip("/").rsplit("/", 1)[-1])
        city = slug_to_text(g.get("city") or "") or india_only
        job = Job(company=company.name, title=title, url=url, location=city,
                  posted_at=(lastmod or "")[:10], source_id=url.rstrip("/"),
                  date_is_posting=False)   # <lastmod> = last page change, not a posting date
        if details < MAX_DETAILS and worth_detail_fetch(title, city):
            details += 1
            try:
                page = _polite_get(company.job_data_url.format(id=g["id"]) if company.job_data_url else url)
            except HttpError as e:
                log.warning("%s: job page failed %s: %s", company.name, url, e)
                page = None
            if page:
                try:
                    info = parse_job_data(page) if company.job_data_url else parse_job_page(page)
                except (ValueError, AttributeError) as e:      # a broken data file: keep the job from its URL, go on
                    log.warning("%s: job data unreadable %s: %s", company.name, url, e)
                    yield job
                    continue
                job.title = info["title"] or title
                job.location = info["location"] or city
                job.remote = info["remote"]
                job.description = info["description"]
                if company.job_text_pattern:
                    parts = [m.group(0) for m in re.finditer(company.job_text_pattern, page, re.S)]
                    if parts:
                        job.description = clean_text("\n".join(parts))[:20000]
                    else:
                        log.warning("%s: job_text_pattern found nothing in %s", company.name, url)
                if info["posted"]:   # the page's own datePosted: a real posting date
                    job.posted_at, job.date_is_posting = info["posted"], True
        yield job
