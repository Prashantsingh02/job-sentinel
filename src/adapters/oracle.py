"""Oracle Recruiting Cloud ("Candidate Experience") adapter.

Career sites like https://jpmc.fa.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_1001
(or branded: https://careers.americanexpress.com/en/sites/CX_1) load their jobs from Oracle's
public REST feed on the same host. No login, no browser needed:

  List:   GET https://{host}/hcmRestApi/resources/latest/recruitingCEJobRequisitions
              ?onlyData=true&expand=requisitionList.secondaryLocations
              &finder=findReqs;siteNumber={site},facetsList=LOCATIONS,limit=25,offset=N,
                      keyword="security",locationId={india},sortBy=POSTING_DATES_DESC
          -> items[0]: TotalJobsCount, requisitionList[] (Id, Title, PostedDate, PrimaryLocation,
             PrimaryLocationCountry, ShortDescriptionStr, secondaryLocations[]), locationsFacet[]
  Detail: GET .../recruitingCEJobRequisitionDetails?expand=all&onlyData=true
              &finder=ById;Id="{id}",siteNumber={site}   -> items[0].ExternalDescriptionStr
  Job page: https://{host}/hcmUI/CandidateExperience/en/sites/{site}/job/{id}

India filter: the LOCATIONS facet lists countries with an Id (American Express: India =
300000000228786). Found once per site and cached in state/oracle_facets.json.
Built 2026-12-08 from Oracle's documented/observed layout; first verified by validate on the PC.
"""
from __future__ import annotations

import json
import logging
import re
import threading
from pathlib import Path
from typing import Iterable
from urllib.parse import quote

from ..http_client import HttpError, get_json, get_text
from ..models import Company, Job
from .. import search_profile
from .workday import worth_detail_fetch

log = logging.getLogger("ats.oracle")

LIMIT = 25
MAX_PAGES_PER_TERM = 8
MAX_DETAILS = 40
INDIA_TERMS = ["security", "SOC", "vulnerability"]
WORLD_TERMS = ["security", "cyber", "vulnerability", "SOC", "SASE"]
FACETS_FILE = Path(__file__).resolve().parents[2] / "state" / "oracle_facets.json"
_lock = threading.Lock()


ORACLE_HOST = re.compile(r"([a-z0-9-]+\.fa(?:\.[a-z0-9-]+)*\.oraclecloud\.com)", re.I)


def _base(company: Company) -> tuple[str, str]:
    host = (company.oracle_host or "").replace("https://", "").replace("http://", "").strip("/")
    if not host or not company.oracle_site:
        raise HttpError(f"{company.name}: oracle_host and oracle_site are required")
    if "oraclecloud.com" not in host:
        host = _resolve_branded(company, host, company.oracle_site)
    return f"https://{host}", company.oracle_site


def _resolve_branded(company: Company, host: str, site: str) -> str:
    """A company's own careers address (careers.americanexpress.com) shows the Oracle site but
    doesn't serve the job feed (validate 2026-12-09: HTML / 403). Its careers page names the real
    Oracle address (xxx.fa.us2.oraclecloud.com): find it once and cache it."""
    key = f"branded:{host}"
    cached = _load().get(key)
    if cached:
        return cached
    found = None
    for path in (f"/en/sites/{site}/jobs", f"/hcmUI/CandidateExperience/en/sites/{site}/jobs", "/"):
        try:
            m = ORACLE_HOST.search(get_text(f"https://{host}{path}", max_429_retries=1))
        except HttpError:
            continue
        if m:
            found = m.group(1).lower()
            break
    if not found:
        raise HttpError(f"{company.name}: {host} does not serve the Oracle job feed and its careers page "
                        "does not name the Oracle address (set oracle_host to the *.oraclecloud.com address)")
    with _lock:
        data = _load()
        data[key] = found
        FACETS_FILE.parent.mkdir(parents=True, exist_ok=True)
        FACETS_FILE.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", "utf-8")
    log.info("%s: Oracle address behind %s is %s", company.name, host, found)
    return found


def _list_url(base: str, site: str, *, keyword: str = "", location_id: str = "", offset: int = 0,
              limit: int = LIMIT) -> str:
    finder = [f"siteNumber={site}", "facetsList=LOCATIONS", f"limit={limit}", f"offset={offset}",
              "sortBy=POSTING_DATES_DESC"]
    if keyword:
        finder.append(f'keyword="{keyword}"')
    if location_id:
        finder.append(f"locationId={location_id}")
    return (f"{base}/hcmRestApi/resources/latest/recruitingCEJobRequisitions?onlyData=true"
            f"&expand=requisitionList.secondaryLocations&finder=findReqs;{quote(','.join(finder), safe='=,;')}")


def _detail_url(base: str, site: str, rid: str) -> str:
    finder = 'Id="' + rid + '",siteNumber=' + site
    return (f"{base}/hcmRestApi/resources/latest/recruitingCEJobRequisitionDetails?expand=all"
            f"&onlyData=true&finder=ById;{quote(finder, safe='=,;')}")


def _first_item(data) -> dict:
    items = (data or {}).get("items") or []
    return items[0] if items and isinstance(items[0], dict) else {}


def find_india_location(item: dict) -> str | None:
    facets = [f for f in item.get("locationsFacet") or [] if f.get("Id") not in (None, "")]
    for f in facets:
        if str(f.get("Name", "")).strip().lower() == "india":
            return str(f["Id"])
    for f in facets:                     # e.g. "India (IN)" / "IN - India" (Fortinet, Uber had no plain "India")
        if re.search(r"\bindia\b", str(f.get("Name", "")), re.I):
            return str(f["Id"])
    if facets:
        log.info("Oracle locations offered (no India): %s", ", ".join(str(f.get("Name")) for f in facets[:15]))
    return None


def _load() -> dict:
    try:
        return json.loads(FACETS_FILE.read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def _india_id(company: Company, base: str, site: str) -> str | None:
    if company.oracle_location_id:
        return str(company.oracle_location_id)
    key = f"{base}/{site}"
    cached = _load().get(key)
    if cached == "none-v2":
        return None
    if cached and str(cached).isdigit():
        return cached
    # missing, or an old "none" saved before 2026-12-09 (treated "none" as a location id -> 0 jobs for
    # Fortinet and Uber): look it up again
    item = _first_item(get_json(_list_url(base, site, limit=1)))
    hit = find_india_location(item)
    with _lock:
        data = _load()
        data[key] = hit or "none-v2"
        FACETS_FILE.parent.mkdir(parents=True, exist_ok=True)
        FACETS_FILE.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", "utf-8")
    log.info("%s: Oracle India location %s", company.name, hit or "not offered")
    return hit


def _location(r: dict) -> str:
    parts = [r.get("PrimaryLocation") or ""]
    parts += [s.get("Name", "") for s in (r.get("secondaryLocations") or []) if isinstance(s, dict)]
    country = r.get("PrimaryLocationCountry") or ""
    loc = ", ".join(p for p in parts if p)
    if country == "IN" and "india" not in loc.lower():
        loc += ", India"
    return loc


def fetch(company: Company) -> Iterable[Job]:
    base, site = _base(company)
    india = _india_id(company, base, site)
    terms = search_profile.terms(INDIA_TERMS) if india else search_profile.terms(WORLD_TERMS, worldwide=True)
    seen: set[str] = set()
    details = 0
    for term in terms:
        offset = 0
        for _ in range(MAX_PAGES_PER_TERM):
            try:
                item = _first_item(get_json(_list_url(base, site, keyword=term, location_id=india or "", offset=offset)))
            except HttpError as e:
                if offset == 0 and term == terms[0]:
                    raise                      # the site itself doesn't answer: report it
                log.warning("%s: oracle search '%s' failed: %s", company.name, term, e)
                break
            reqs = item.get("requisitionList") or []
            if not reqs:
                break
            for r in reqs:
                rid = str(r.get("Id") or "")
                if not rid or rid in seen:
                    continue
                seen.add(rid)
                title = (r.get("Title") or "").strip()
                loc = _location(r)
                desc = r.get("ShortDescriptionStr") or ""
                if worth_detail_fetch(title, loc) and details < MAX_DETAILS:
                    details += 1
                    try:
                        d = _first_item(get_json(_detail_url(base, site, rid)))
                        desc = d.get("ExternalDescriptionStr") or desc
                        if d.get("ExternalQualificationsStr"):
                            desc += "\n" + d["ExternalQualificationsStr"]
                    except HttpError as e:
                        log.warning("%s: oracle detail %s failed: %s", company.name, rid, e)
                yield Job(
                    company=company.name, title=title,
                    url=f"{base}/hcmUI/CandidateExperience/en/sites/{site}/job/{rid}",
                    location=loc, description=desc, posted_at=(r.get("PostedDate") or "")[:10],
                    remote="remote" in (loc + " " + (r.get("WorkplaceType") or "")).lower(),
                    source_id=rid,
                )
            offset += LIMIT
            if offset >= int(item.get("TotalJobsCount") or 0):
                break
