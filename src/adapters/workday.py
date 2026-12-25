"""Workday (used by CrowdStrike, Fortinet, Tenable, Qualys, many enterprises).

Workday has no official public API, but every hosted board exposes the same
internal endpoint its own frontend calls:

  POST https://{host}/wday/cxs/{tenant}/{path}/jobs
  body: {"appliedFacets": {}, "limit": 20, "offset": N, "searchText": "..."}

Config needs: workday_host (e.g. crowdstrike.wd5.myworkdayjobs.com) and
workday_path (the board name in the careers URL, e.g. crowdstrikecareers).
The tenant is the first label of the host, unless `workday_tenant` is set (Ribbon: vhr_genband).

Edge cases:
- limit is capped at 20 by Workday → paginate.
- We issue ONE search per configured search term (searchText narrows massively),
  then de-dup by job id across searches.
- Job detail (description) requires a second call per job to
  /wday/cxs/{tenant}/{path}{externalPath} — done only for shortlisted titles.
- 'postedOn' is a human string ("Posted 3 Days Ago") — kept as-is, informational.
"""
from __future__ import annotations

import json
import logging
import re
import threading
import time
from pathlib import Path
from typing import Iterable

from ..http_client import HttpError, RateLimited, post_json, get_json
from ..matcher import DEFAULT_EXCLUDE_TITLE_PATTERNS, location_ok
from ..dates import parse_posted
from ..models import Company, Job

log = logging.getLogger("ats.workday")

LIMIT = 20
MAX_PAGES_PER_TERM = 10   # legacy cap used by the standalone audit tool only
# Aligned with shared/REQUIREMENTS.md keywords (2026-12-08). "security" also covers
# "security engineer", "network security", "Security Service Edge".
SEARCH_TERMS = ["security", "cyber", "vulnerability", "SOC", "SASE", "ZIA", "ZPA"]   # no India filter known
INDIA_SEARCH_TERMS = ["security", "SOC", "vulnerability"]   # with the board's India filter: few, tiny pages
FACETS_FILE = Path(__file__).resolve().parents[2] / "state" / "workday_facets.json"
_facets_lock = threading.Lock()

_PLAUSIBLE = re.compile(
    r"secur|cyber|network|soc\b|siem|edr|threat|vulnerab|exposure|firewall|sase|"
    r"zero\s*trust|incident|appsec|infosec|mdr[\s-]+analyst|\bzia\b|\bzpa\b|\buvm\b|zscaler",
    re.IGNORECASE,
)
_EXCLUDED_TITLE = [re.compile(p, re.IGNORECASE) for p in DEFAULT_EXCLUDE_TITLE_PATTERNS]
_MULTI_LOCATION = re.compile(r"^\s*\d+\s+locations?\s*$", re.IGNORECASE)

# ---- Global Workday throttle (2026-12-08) ---------------------------------
# The first live run got hundreds of HTTP 429 "too many requests" from Workday:
# several worker threads hit different Workday tenants at once, and the adapter
# fetched the detail page of EVERY security-ish job (mostly US sales roles).
# Workday appears to rate-limit across tenants, so ALL Workday calls in the run
# go through one lock with a minimum gap between them.
# Workday diagnosis 2026-12-08 (35 boards, 2 requests each, 6s apart): a 2nd request 6s after a
# successful one was often refused, and most boards refused even the first. Workday allows
# GitHub's (shared) servers very few requests, so the bot now asks rarely and asks narrowly.
WORKDAY_GAP_S = 30.0
WORKDAY_429_RETRIES = 1          # one short wait, then give up on that company for this run
WORKDAY_MAX_LIMITED_TENANTS = 3  # after 3 companies are rate-limited, skip all remaining Workday this run
WORKDAY_BUDGET_S = 25 * 60   # all Workday work in one run must fit well inside the 40-min job limit
_wd_lock = threading.Lock()
_wd_last = [0.0]
_wd_start: list[float] = []
_wd_limited: set[str] = set()     # tenants that answered 429 this run
# PC mode (home connection): companies run side by side; each Workday site gets its own gap,
# plus a small gap across all sites so the home connection never floods Workday.
PER_HOST = False
HOST_GAP_S = 3.0
GLOBAL_GAP_S = 0.5
COMPANY_BUDGET_S = 12 * 60        # one slow company (Accenture timed out 2026-12-08) can't eat the run
POSTED_SINCE = None               # datetime.date: skip details of postings older than this (PC run window)
POSTED_SINCE_FOR: dict = {}       # company name -> its own earlier date (first look at a company, src/main.py)
_host_locks: dict[str, threading.Lock] = {}
_host_last: dict[str, float] = {}
_host_start: dict[str, float] = {}


def configure_for_pc() -> None:
    """Home connection: Workday doesn't treat it like GitHub's shared servers, so ask faster and allow longer."""
    global WORKDAY_BUDGET_S, PER_HOST
    PER_HOST = True
    WORKDAY_BUDGET_S = 60 * 60


class WorkdayBudgetExceeded(HttpError):
    pass


def _today():
    import datetime as _dt
    return _dt.datetime.now(_dt.timezone.utc).date()


def _host_of(url: str) -> str:
    m = re.match(r"https?://([^/]+)", url or "")
    return m.group(1).lower() if m else ""


def _wd_call(fn, *args, **kwargs):
    if PER_HOST:
        return _wd_call_per_host(fn, *args, **kwargs)
    with _wd_lock:
        if not _wd_start:
            _wd_start.append(time.monotonic())
        if time.monotonic() - _wd_start[0] > WORKDAY_BUDGET_S:
            raise WorkdayBudgetExceeded("Workday time budget for this run used up; rest next run")
        if len(_wd_limited) >= WORKDAY_MAX_LIMITED_TENANTS:
            raise RateLimited(f"Workday is rate-limiting this runner ({len(_wd_limited)} companies got 429); "
                              "skipping remaining Workday companies this run")
        kwargs.setdefault("max_429_retries", WORKDAY_429_RETRIES)
        wait = WORKDAY_GAP_S - (time.monotonic() - _wd_last[0])
        if wait > 0:
            time.sleep(wait)
        try:
            return fn(*args, **kwargs)
        finally:
            _wd_last[0] = time.monotonic()


def _wd_call_per_host(fn, *args, **kwargs):
    host = _host_of(args[0] if args else "")
    with _wd_lock:
        lock = _host_locks.setdefault(host, threading.Lock())
        now = time.monotonic()
        if not _wd_start:
            _wd_start.append(now)
        _host_start.setdefault(host, now)
    if time.monotonic() - _wd_start[0] > WORKDAY_BUDGET_S:
        raise WorkdayBudgetExceeded("Workday time budget for this run used up; rest next run")
    if time.monotonic() - _host_start[host] > COMPANY_BUDGET_S:
        raise WorkdayBudgetExceeded(f"{host}: company time limit ({COMPANY_BUDGET_S // 60} min) reached; rest next run")
    if len(_wd_limited) >= WORKDAY_MAX_LIMITED_TENANTS:
        raise RateLimited(f"Workday is rate-limiting this connection ({len(_wd_limited)} companies got 429); "
                          "skipping remaining Workday companies this run")
    kwargs.setdefault("max_429_retries", WORKDAY_429_RETRIES)
    with lock:
        wait = HOST_GAP_S - (time.monotonic() - _host_last.get(host, 0.0))
        if wait > 0:
            time.sleep(wait)
        with _wd_lock:                       # small gap across ALL Workday sites
            gwait = GLOBAL_GAP_S - (time.monotonic() - _wd_last[0])
            if gwait > 0:
                time.sleep(gwait)
            _wd_last[0] = time.monotonic()
        try:
            return fn(*args, **kwargs)
        finally:
            _host_last[host] = time.monotonic()


def worth_detail_fetch(title: str, location_text: str, india_filtered: bool = False) -> bool:
    """Decide from the search result alone whether the job could possibly match.

    Detail calls are the expensive part. Skip them for excluded titles (sales,
    VP...) and for locations that already fail the India/remote policy (e.g.
    "USA - Remote", "Austin, TX"). "3 Locations" or a blank location can't be
    judged yet, so those are fetched.
    """
    if not _PLAUSIBLE.search(title or ""):
        return False
    if any(p.search(title or "") for p in _EXCLUDED_TITLE):
        return False
    loc = (location_text or "").strip()
    # With the board's own India filter on, every result is in India; office codes such as
    # "BLR-EGL" carry no city name and were wrongly dropped here (found 2026-12-09).
    if india_filtered or not loc or _MULTI_LOCATION.match(loc):
        return True
    ok, _ = location_ok(Job(company="", title=title, url="", location=loc))
    return ok


def _endpoint(company: Company) -> tuple[str, str, str]:
    host = (company.workday_host or "").strip("/")
    path = (company.workday_path or "").strip("/")
    if not host or not path:
        raise ValueError(f"{company.name}: workday_host and workday_path are required")
    tenant = (company.workday_tenant or "").strip() or host.split(".")[0]
    return host, tenant, path


INDIA_PLACE = re.compile(
    r"\b(india|ind|bangalore|bengaluru|hyderabad|pune|chennai|mumbai|gurgaon|gurugram|noida|new delhi|delhi|"
    r"kolkata|ahmedabad|kochi|cochin|trivandrum|thiruvananthapuram|jaipur|mohali|chandigarh|coimbatore|indore|"
    r"mysore|mysuru|vadodara|gandhinagar|nagpur|bhubaneswar|visakhapatnam|karnataka|maharashtra|telangana|"
    r"tamil nadu|haryana|uttar pradesh|gujarat|kerala)\b", re.I)


def find_india_facet(data: dict) -> dict | None:
    """Return the board's India filter: {"param": ..., "ids": [...]}, or None.

    1. A country option "India" (Workday nests it, e.g. locationMainGroup -> locationCountry -> India;
       the key to send back is the INNERMOST facetParameter that holds it).
    2. Otherwise (16 boards on 2026-12-08: Cisco, PayPal, Intel...) the board only lists places
       ("Bangalore, India", "IND - Pune"): use every India place in ONE location filter.
    """
    found: dict[str, list[str]] = {}       # facetParameter -> India place ids

    def collect(values, param):
        for v in values or []:
            inner = v.get("facetParameter") or param
            if v.get("values"):
                collect(v["values"], inner)
            elif v.get("id") and INDIA_PLACE.search(str(v.get("descriptor", ""))):
                found.setdefault(param, []).append(v["id"])
    for f in data.get("facets") or []:
        collect(f.get("values"), f.get("facetParameter", ""))
    country = _find_country(data)
    if country:
        # An "India" option can sit in the same list as the offices (Qualys 2026-12-20: "India" and
        # "Pune" are both offices, and its 159 Pune jobs are not under "India"). So the filter takes
        # "India" plus every India place in that same list. A real country list holds no cities,
        # so there it stays just "India".
        same = [i for i in found.get(country["param"], []) if i != country["id"]]
        return {"param": country["param"], "ids": [country["id"]] + same}
    if not found:
        return None
    param = max(found, key=lambda k: len(found[k]))
    return {"param": param, "ids": found[param]}


def _find_country(data: dict) -> dict | None:
    def walk(values, param):
        for v in values or []:
            inner = v.get("facetParameter") or param
            if v.get("values"):
                hit = walk(v["values"], inner)
                if hit:
                    return hit
            elif str(v.get("descriptor", "")).strip().lower() == "india" and v.get("id"):
                return {"param": param, "id": v["id"]}
        return None
    for f in data.get("facets") or []:
        hit = walk(f.get("values"), f.get("facetParameter", ""))
        if hit:
            return hit
    return None


def _load_facets() -> dict:
    try:
        return json.loads(FACETS_FILE.read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def _save_facet(key: str, value: dict | str) -> None:
    with _facets_lock:
        data = _load_facets()
        data[key] = value
        FACETS_FILE.parent.mkdir(parents=True, exist_ok=True)
        FACETS_FILE.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", "utf-8")


def _india_filter(company: Company, search_url: str, tenant: str) -> dict | None:
    """Known India filter for this board (cached in state/workday_facets.json), discovering it
    with ONE unfiltered request the first time. Returns None if the board has no India filter."""
    key = f"{company.workday_host}/{company.workday_path}"
    cached = _load_facets().get(key)
    if cached == "none-v2":
        return None
    if isinstance(cached, dict):
        if "ids" in cached:
            return cached
        # old {"param", "id"} saved before 2026-12-08 22:30, when cities weren't looked for.
        # A country list ("locationCountry" etc.) stays as it was. A "locations" list is a list of
        # places, so Indian cities may sit next to "India" (Qualys: "India" 0 jobs, "Pune" 159): find again.
        if cached.get("param") != "locations":
            return {"param": cached["param"], "ids": [cached["id"]]}
    # missing, the old "none", or an old "locations" entry (above): discover again
    try:
        data = _wd_call(post_json, search_url, {"appliedFacets": {}, "limit": LIMIT, "offset": 0, "searchText": ""})
    except RateLimited:
        _wd_limited.add(tenant)
        raise
    hit = find_india_facet(data)
    _save_facet(key, hit or "none-v2")
    log.info("%s: Workday India filter %s", company.name,
             f"{hit['param']} ({len(hit['ids'])} value(s))" if hit else "not offered")
    return hit


def fetch(company: Company) -> Iterable[Job]:
    host, tenant, path = _endpoint(company)
    search_url = f"https://{host}/wday/cxs/{tenant}/{path}/jobs"
    seen: set[str] = set()

    india = _india_filter(company, search_url, tenant)
    facets = {india["param"]: list(india["ids"])} if india else {}
    terms = INDIA_SEARCH_TERMS if india else SEARCH_TERMS

    for term in terms:
        offset, total = 0, 0
        while True:  # page to the reported total; _wd_call enforces time/rate limits
            try:
                data = _wd_call(post_json, search_url, {
                    "appliedFacets": facets, "limit": LIMIT, "offset": offset, "searchText": term,
                })
            except RateLimited:
                _wd_limited.add(tenant)
                raise
            except WorkdayBudgetExceeded:
                raise
            except HttpError as e:
                log.warning("%s: workday search '%s' failed: %s", company.name, term, e)
                raise
            postings = data.get("jobPostings", []) or []
            if not postings:
                break
            from . import note_listed
            note_listed(company, len(seen) + len(postings))
            # Workday gives the real total only on the first page (later pages can say 0)
            total = max(total, int(data.get("total") or 0))
            for p in postings:
                ext = p.get("externalPath", "")
                jid = ext or p.get("bulletFields", [""])[0]
                if not jid or jid in seen:
                    continue
                seen.add(jid)
                title = (p.get("title") or "").strip()
                loc = p.get("locationsText", "") or ""
                if not worth_detail_fetch(title, loc, india_filtered=bool(india)):
                    continue
                since = POSTED_SINCE_FOR.get(company.name, POSTED_SINCE)
                if since is not None:
                    posted = parse_posted(p.get("postedOn", ""), _today())
                    if posted is not None and posted < since:
                        continue          # outside the PC run window: would never be sent
                desc, url = "", f"https://{host}/{path}{ext}"
                try:
                    detail = _wd_call(get_json, f"https://{host}/wday/cxs/{tenant}/{path}{ext}")
                    info = detail.get("jobPostingInfo") or {}
                    desc = info.get("jobDescription", "") or ""
                    loc = info.get("location", loc) or loc
                    extra = info.get("additionalLocations") or []
                    if extra:
                        loc = ", ".join([loc, *extra])
                    url = info.get("externalUrl") or url
                except RateLimited:
                    _wd_limited.add(tenant)
                    raise
                except WorkdayBudgetExceeded:
                    raise
                except HttpError as e:
                    log.warning("%s: workday detail failed %s: %s", company.name, ext, e)
                yield Job(
                    company=company.name,
                    title=title,
                    url=url,
                    location=loc,
                    description=desc,
                    posted_at=p.get("postedOn", ""),
                    remote="remote" in loc.lower(),
                    source_id=jid,
                )
            offset += LIMIT
            if offset >= total:
                break
