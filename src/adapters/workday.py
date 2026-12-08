"""Workday (used by CrowdStrike, Fortinet, Tenable, Qualys, many enterprises).

Workday has no official public API, but every hosted board exposes the same
internal endpoint its own frontend calls:

  POST https://{host}/wday/cxs/{tenant}/{path}/jobs
  body: {"appliedFacets": {}, "limit": 20, "offset": N, "searchText": "..."}

Config needs: workday_host (e.g. crowdstrike.wd5.myworkdayjobs.com) and
workday_path (the board name in the careers URL, e.g. crowdstrikecareers).
The tenant is the first label of the host.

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
from ..models import Company, Job

log = logging.getLogger("ats.workday")

LIMIT = 20
MAX_PAGES_PER_TERM = 10   # 200 results per search term
# Aligned with shared/REQUIREMENTS.md keywords (2026-12-08). "security" also covers
# "security engineer", "network security", "Security Service Edge".
SEARCH_TERMS = ["security", "cyber", "vulnerability", "SOC", "SASE", "ZIA", "ZPA"]   # no India filter known
INDIA_SEARCH_TERMS = ["security", "SOC", "vulnerability"]   # with the board's India filter: few, tiny pages
FACETS_FILE = Path(__file__).resolve().parents[2] / "state" / "workday_facets.json"
_facets_lock = threading.Lock()

_PLAUSIBLE = re.compile(
    r"secur|cyber|network|soc\b|siem|edr|threat|vulnerab|exposure|firewall|sase|"
    r"zero\s*trust|incident|appsec|infosec|\bzia\b|\bzpa\b|\buvm\b|zscaler",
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


def configure_for_pc() -> None:
    """Home connection: Workday doesn't treat it like GitHub's shared servers, so ask faster and allow longer."""
    global WORKDAY_GAP_S, WORKDAY_BUDGET_S
    WORKDAY_GAP_S = 5.0
    WORKDAY_BUDGET_S = 90 * 60


class WorkdayBudgetExceeded(HttpError):
    pass


def _wd_call(fn, *args, **kwargs):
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


def worth_detail_fetch(title: str, location_text: str) -> bool:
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
    if not loc or _MULTI_LOCATION.match(loc):
        return True
    ok, _ = location_ok(Job(company="", title=title, url="", location=loc))
    return ok


def _endpoint(company: Company) -> tuple[str, str, str]:
    host = (company.workday_host or "").strip("/")
    path = (company.workday_path or "").strip("/")
    if not host or not path:
        raise ValueError(f"{company.name}: workday_host and workday_path are required")
    tenant = host.split(".")[0]
    return host, tenant, path


def find_india_facet(data: dict) -> dict | None:
    """Return {"param": ..., "id": ...} for the board's India filter, or None.

    Workday nests location facets, e.g. locationMainGroup -> locationCountry -> India.
    The key to send back in appliedFacets is the INNERMOST facetParameter that holds India.
    """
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
    if cached == "none":
        return None
    if isinstance(cached, dict):
        return cached
    try:
        data = _wd_call(post_json, search_url, {"appliedFacets": {}, "limit": LIMIT, "offset": 0, "searchText": ""})
    except RateLimited:
        _wd_limited.add(tenant)
        raise
    hit = find_india_facet(data)
    _save_facet(key, hit or "none")
    log.info("%s: Workday India filter %s", company.name, f"{hit['param']}={hit['id']}" if hit else "not offered")
    return hit


def fetch(company: Company) -> Iterable[Job]:
    host, tenant, path = _endpoint(company)
    search_url = f"https://{host}/wday/cxs/{tenant}/{path}/jobs"
    seen: set[str] = set()

    india = _india_filter(company, search_url, tenant)
    facets = {india["param"]: [india["id"]]} if india else {}
    terms = INDIA_SEARCH_TERMS if india else SEARCH_TERMS

    for term in terms:
        offset = 0
        for _ in range(MAX_PAGES_PER_TERM):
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
                break
            postings = data.get("jobPostings", []) or []
            if not postings:
                break
            for p in postings:
                ext = p.get("externalPath", "")
                jid = ext or p.get("bulletFields", [""])[0]
                if not jid or jid in seen:
                    continue
                seen.add(jid)
                title = (p.get("title") or "").strip()
                loc = p.get("locationsText", "") or ""
                if not worth_detail_fetch(title, loc):
                    continue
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
            if offset >= int(data.get("total", 0)):
                break
