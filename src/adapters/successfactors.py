"""SAP SuccessFactors careers sites ("Recruiting Marketing": ZF, Volvo Group, Alstom, TE...).

Built from real pages Prashant saved (jobs.zf.com, jobs.volvogroup.com, 2026-12-09):
  search: {sf_url}/search/?q={term}&locationsearch=India&startrow={K}
  rows:   <tr class="data-row"> ... <a href="/job/<Slug>/<id>/" class="jobTitle-link">Title</a>
          ... <span class="jobLocation"> Bangalore, IN, 562122 </span>
  total:  "Results <b>1 – 15</b> of <b>15</b>"; larger sets page with startrow. 25 per page on many sites, 10 on
          others (McDonald's, 2026-12-25), so the next page starts after the rows actually shown
  detail: the /job/... page (server-rendered) for the description
The site applies the India filter (locationsearch). Search text also matches descriptions, so
non-security titles come back too; the matcher filters them.
Config: sf_url = the site root, e.g. https://jobs.zf.com

FEED MODE (newer SuccessFactors sites with no job table in the page: TE Connectivity, Standard
Chartered, 2026-12-09): set sf_feed_locale (e.g. en_US / en_GB). Reads
  {sf_url}/services/rss/job/?locale={locale}&keywords={term}
  -> 20 newest matching jobs per term; title "Job Title (Bangalore, KA, IN, 560066)", link, pubDate,
     description. No location filter in the feed: only items whose location is in India are kept.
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

log = logging.getLogger("ats.successfactors")

MAX_ROWS_PER_TERM = 225
MAX_PAGES_PER_TERM = 15        # 10-a-page sites need more pages for the same jobs
MAX_DETAILS = 200        # EY had 126 security-titled India jobs on 2026-12-26; the ones not opened passed with no experience check
TERMS = ["security", "cyber", "SOC", "vulnerability"]
# Attributes in any order: some sites put id/style before class (Axis Max Life, 2026-12-23).
ROW = re.compile(r'<tr\b[^>]*\bclass="data-row[^"]*"[^>]*>(.*?)</tr>', re.S)
# One link at a time, attributes in any order. The address may start with a brand ("/Nomura/job/...") and the
# class may go on ("jobTitle-link fontcolor...", HSBC): real pages of 2026-12-25.
_A = re.compile(r"<a\b")
_HREF = re.compile(r'\bhref="((?:/[^"/]+)?/job/[^"]+)"')
_CLASS = re.compile(r'\bclass="jobTitle-link(?:\s[^"]*)?"')


def _title_links(html: str) -> Iterable[tuple[str, str]]:
    """(address, title) of every job title link."""
    for part in _A.split(html)[1:]:
        attrs, _, rest = part.partition(">")
        text, closed, _ = rest.partition("</a>")
        if not closed:
            continue
        href = _HREF.search(attrs)
        if href and _CLASS.search(attrs):
            yield href.group(1), text


LOC = re.compile(r'<span class="jobLocation">\s*([^<]*?)\s*</span>')
TOTAL = re.compile(r"of\s*<b>\s*([\d,.]+)\s*</b>", re.I)
JOB_ID = re.compile(r"/(\d{5,})/?$")
TAG = re.compile(r"<[^>]+>")


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", htmllib.unescape(TAG.sub(" ", s or ""))).strip()


def parse_rows(page: str, base: str) -> list[dict]:
    out, seen = [], set()
    for row in ROW.findall(page):
        link = next(iter(_title_links(row)), None)
        if not link:
            continue
        href, title = link[0], _clean(link[1])
        idm = JOB_ID.search(htmllib.unescape(href))
        jid = idm.group(1) if idm else href
        if jid in seen:
            continue
        seen.add(jid)
        locs = [_clean(x) for x in LOC.findall(row) if _clean(x)]
        out.append({"id": jid, "title": title, "url": urljoin(base + "/", htmllib.unescape(href).lstrip("/")),
                    "location": locs[0] if locs else ""})
    return out


# TILE layout (Air India, Schaeffler, Tata AutoComp; from the owner's Chrome check 2026-12-23, described,
# not saved): li.job-tile cards with a.jobTitle-link; the city sits in an element with id
# "job-<id>-desktop-section-city-value"; each job appears twice (desktop + mobile copy); no posted date.
# HSBC (real page 2026-12-25) calls the field "location" instead of "city": "Mumbai, MH, IN, 400063".
CITY = re.compile(r'id="job-(\d+)-desktop-section-(?:city|location)-value"[^>]*>\s*([^<]*?)\s*<')


def parse_tiles(page: str, base: str) -> list[dict]:
    if "job-tile" not in page:
        return []
    cities = {jid: _clean(c) for jid, c in CITY.findall(page)}
    out, seen = [], set()
    for href, text in _title_links(page):
        href = htmllib.unescape(href)
        idm = JOB_ID.search(href)
        jid = idm.group(1) if idm else href
        if jid in seen:                      # desktop and mobile copies of the same job
            continue
        seen.add(jid)
        out.append({"id": jid, "title": _clean(text),
                    "url": urljoin(base + "/", href.lstrip("/")), "location": cities.get(jid, "")})
    return out


# JSON layout (BT, Danfoss, Worldline; checked against real replies saved from the owner's Chrome 2026-12-23,
#   tests/fixtures/sf_json_*.json). No cookie or CSRF token needed; Content-Type application/json (else 415).
#   A reply with no jobSearchResult and totalJobs 0 ({"totalJobs": 0}) = no jobs; a wrong locale gives that too.
#   Any other reply without the list is an error (so the HTML search is tried and validate shows its keys).
#   Danfoss: no brandUrl, urlTitle already escaped (used as is), places "Pune, IND". Worldline: dates M/d/yy.
#   POST {sf_url}/services/recruiting/v1/jobs, JSON body below, no cookie; 10 per page (pageNumber 0, 1 ...)
#   reply {"jobSearchResult": [{"response": {id, unifiedStandardTitle, unifiedUrlTitle/urlTitle,
#          unifiedStandardStart, jobLocationShort[], brandUrl}}], "totalJobs": N}
#   link {sf_url}/<brandUrl>/job/<unifiedUrlTitle>/<id>-<locale> (without <brandUrl>/ when it is empty)
#   dates "dd/MM/yyyy" or "M/d/yy". The locale matters per site (Danfoss en_GB; en_US gives 0).
JSON_PAGE = 10
JSON_MAX_PAGES = 20


def _json_date(s: str) -> str:
    m = re.match(r"^\s*(\d{1,2})/(\d{1,2})/(\d{2}|\d{4})\s*$", str(s or ""))
    if not m:
        return ""
    a, b, y = (int(x) for x in m.groups())
    day, month, year = (a, b, y) if len(m.group(3)) == 4 else (b, a, 2000 + y)   # dd/MM/yyyy | M/d/yy
    try:
        import datetime as _dt
        return _dt.date(year, month, day).isoformat()
    except ValueError:
        return ""


def json_body(locale: str, keywords: str, page: int, india: bool = True) -> dict:
    return {"locale": locale, "pageNumber": page, "sortBy": "", "keywords": keywords,
            "location": "India" if india else "", "facetFilters": {}, "brand": "", "skills": [],
            "categoryId": 0, "alertId": "", "rcmCandidateId": ""}


def _json_jobs(company: Company, base: str) -> Iterable[Job]:
    from ..http_client import post_json
    loc_ = company.sf_json_locale
    seen: set[str] = set()
    for n, term in enumerate(TERMS):
        for p in range(JSON_MAX_PAGES):
            data = post_json(f"{base}/services/recruiting/v1/jobs",
                             json_body(loc_, term, p, company.sf_location_search))
            no_list_zero = (isinstance(data, dict) and "jobSearchResult" not in data and "error" not in data
                            and str(data.get("totalJobs", "")).strip() == "0")
            if not no_list_zero and (not isinstance(data, dict) or "error" in data or "jobSearchResult" not in data):
                # say what DID come back, so the next validate shows the real reply shape
                got_keys = sorted(data)[:12] if isinstance(data, dict) else type(data).__name__
                raise HttpError(f"{company.name}: SuccessFactors JSON reply keys {got_keys}, "
                                f"no jobSearchResult (page {p}, '{term}')")
            if no_list_zero:
                # saved replies 2026-12-23: {"totalJobs": 0} with no list = nothing matched (also what a
                # wrong locale gives, so a site with 0 for every term needs its locale checked)
                log.info("%s: SuccessFactors JSON: no jobs for '%s' (reply keys %s)", company.name, term, sorted(data)[:12])
                break
            items = data.get("jobSearchResult") or []
            for it in items:
                r = (it.get("response") if isinstance(it, dict) else None) or {}
                jid = str(r.get("id") or "").strip()
                title = str(r.get("unifiedStandardTitle") or r.get("title") or "").strip()
                if not jid or not title or jid in seen:
                    continue
                seen.add(jid)
                slug = r.get("unifiedUrlTitle") or r.get("urlTitle") or re.sub(r"[^A-Za-z0-9]+", "-", title).strip("-")
                brand = str(r.get("brandUrl") or "").strip("/")
                url = f"{base}/{brand + '/' if brand else ''}job/{slug}/{jid}-{loc_}"
                locs = [str(x).strip() for x in (r.get("jobLocationShort") or []) if str(x).strip()]
                # label each entry whose country code is India: "Mangalore, KA, IN" (2-letter) or
                # "Oragadam, IND" (Danfoss, 3-letter; owner OK 2026-12-23), even when other places come first
                locs = [x + " (India)" if (IN_CODE.search(x) and not INDIA_PLACE.search(x)) or
                        (IND_CODE.search(x) and not re.search(r"\bindia\b", x, re.I)) else x for x in locs]
                loc = "; ".join(dict.fromkeys(locs))
                yield Job(company=company.name, title=title, url=url,
                          location=loc or ("India" if company.sf_location_search else ""),
                          posted_at=_json_date(r.get("unifiedStandardStart")),
                          remote="remote" in loc.lower(), source_id=jid)
            try:
                total = int(data.get("totalJobs") or 0)
            except (TypeError, ValueError):
                raise HttpError(f"{company.name}: SuccessFactors JSON totalJobs is not a number")
            if not items or (p + 1) * JSON_PAGE >= total:
                break


def _total(page: str) -> int | None:
    m = TOTAL.search(page)
    try:
        return int(m.group(1).replace(",", "").replace(".", "")) if m else None
    except ValueError:
        return None


ITEM = re.compile(r"<item>(.*?)</item>", re.S)
TITLE_LOC = re.compile(r"^(.*)\(([^()]*)\)\s*$", re.S)
IN_CODE = re.compile(r"(?:^|,)\s*IN\s*(?:,|$)")
IND_CODE = re.compile(r"(?:^|,)\s*IND\s*(?:,|$)")


def _tag(item: str, name: str) -> str:
    m = re.search(rf"<{name}>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</{name}>", item, re.S)
    return htmllib.unescape(m.group(1)).strip() if m else ""


def parse_feed(xml: str) -> list[dict]:
    out = []
    for it in ITEM.findall(xml):
        full = _tag(it, "title")
        m = TITLE_LOC.match(full)
        title, loc = (m.group(1).strip(), m.group(2).strip()) if m else (full, "")
        link = _tag(it, "link")
        idm = re.search(r"/(\d{5,})/", link)
        out.append({"id": idm.group(1) if idm else link, "title": title, "location": loc,
                    "url": re.sub(r"\?feedId=.*$", "", link), "date": _tag(it, "pubDate"),
                    "description": clean_text(htmllib.unescape(_tag(it, "description")))[:20000]})
    return out


def _is_india(loc: str) -> bool:
    return bool(INDIA_PLACE.search(loc) or IN_CODE.search(loc))


def _feed_jobs(company: Company, base: str) -> Iterable[Job]:
    from email.utils import parsedate_to_datetime
    seen: set[str] = set()
    for n, term in enumerate(TERMS):
        url = f"{base}/services/rss/job/?{urlencode({'locale': company.sf_feed_locale, 'keywords': term})}"
        try:
            xml = get_text(url)
        except HttpError:
            if n == 0:
                raise
            continue
        if n == 0 and "<rss" not in xml[:500]:
            raise HttpError(f"{company.name}: {base}/services/rss/job/ is not a job feed")
        for r in parse_feed(xml):
            if r["id"] in seen or not _is_india(r["location"]):
                continue
            seen.add(r["id"])
            try:
                posted = parsedate_to_datetime(r["date"]).date().isoformat() if r["date"] else ""
            except (TypeError, ValueError):
                posted = ""
            loc = r["location"] if INDIA_PLACE.search(r["location"]) else r["location"] + " (India)"
            yield Job(company=company.name, title=r["title"], url=r["url"], location=loc,
                      description=r["description"], posted_at=posted, remote="remote" in r["title"].lower(),
                      source_id=r["id"])


def fetch(company: Company) -> Iterable[Job]:
    base = (company.sf_url or "").rstrip("/")
    if not base:
        raise HttpError(f"{company.name}: sf_url is required")
    if company.sf_feed_locale:
        yield from _feed_jobs(company, base)
        return
    json_err = None
    if company.sf_json_locale:
        # JSON first; if the site refuses it (401 etc.) before any job came back, use the HTML search
        got = 0
        try:
            for j in _json_jobs(company, base):
                got += 1
                yield j
            return
        except HttpError as e:
            if got:
                raise
            json_err = e
            log.info("%s: SuccessFactors JSON search failed (%s); trying the HTML search", company.name, e)
    try:
        yield from _html_jobs(company, base)
    except HttpError as e:
        if json_err is not None:      # both failed: JSON reason first (validate prints only 160 chars)
            raise HttpError(f"JSON search: {json_err} | then HTML search: {e}") from e
        raise


def _html_jobs(company: Company, base: str) -> Iterable[Job]:
    seen: set[str] = set()
    details = 0
    for term in TERMS:
        start, term_seen = 0, set()
        for _ in range(MAX_PAGES_PER_TERM):
            q = {"q": term, "startrow": start}
            if company.sf_location_search:
                q["locationsearch"] = "India"
            url = f"{base}/search/?{urlencode(q)}"
            try:
                page = get_text(url)
            except HttpError:
                if term == TERMS[0] and start == 0:
                    raise
                break
            rows = parse_rows(page, base) or parse_tiles(page, base)
            if not rows and term == TERMS[0] and start == 0 and "jobTitle-link" not in page and "data-row" not in page:
                raise HttpError(f"{company.name}: no SuccessFactors job list on {base}/search/ (layout not recognised)")
            new = [r for r in rows if r["id"] not in seen]
            for r in new:
                seen.add(r["id"])
                desc = ""
                if worth_detail_fetch(r["title"], r["location"] or "India") and details < MAX_DETAILS:
                    details += 1
                    if not robots_allows(r["url"], lambda u: get_text(u)):
                        log.info("%s: detail %s not opened (robots.txt)", company.name, r["id"])
                    else:
                        try:
                            desc = clean_text(get_text(r["url"]))[:20000]
                        except HttpError as e:
                            log.warning("%s: detail %s failed: %s", company.name, r["id"], e)
                loc = r["location"]
                if loc and not INDIA_PLACE.search(loc) and ", IN" in loc:
                    loc += " (India)"             # "Bangalore, IN, 562122" style: city + country code
                yield Job(company=company.name, title=r["title"], url=r["url"], location=loc or ("India" if company.sf_location_search else ""),
                          description=desc, posted_at="", remote="remote" in loc.lower(), source_id=r["id"])
            total = _total(page)
            start += len(rows)
            # Jobs seen under an EARLIER term don't end this one. A page with nothing new for this term does:
            # the site ignores startrow, or the list is over.
            ids = {r["id"] for r in rows}
            if ids <= term_seen or start >= (MAX_ROWS_PER_TERM if total is None else min(total, MAX_ROWS_PER_TERM)):
                break
            term_seen |= ids
