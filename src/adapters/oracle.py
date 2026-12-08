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
import threading
from pathlib import Path
from typing import Iterable
from urllib.parse import quote

from ..http_client import HttpError, get_json
from ..models import Company, Job
from .workday import worth_detail_fetch

log = logging.getLogger("ats.oracle")

LIMIT = 25
MAX_PAGES_PER_TERM = 8
MAX_DETAILS = 40
INDIA_TERMS = ["security", "SOC", "vulnerability"]
WORLD_TERMS = ["security", "cyber", "vulnerability", "SOC", "SASE"]
FACETS_FILE = Path(__file__).resolve().parents[2] / "state" / "oracle_facets.json"
_lock = threading.Lock()


def _base(company: Company) -> tuple[str, str]:
    host = (company.oracle_host or "").replace("https://", "").replace("http://", "").strip("/")
    if not host or not company.oracle_site:
        raise HttpError(f"{company.name}: oracle_host and oracle_site are required")
    return f"https://{host}", company.oracle_site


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
    for f in item.get("locationsFacet") or []:
        if str(f.get("Name", "")).strip().lower() == "india" and f.get("Id") not in (None, ""):
            return str(f["Id"])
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
    if cached == "none":
        return None
    if cached:
        return cached
    item = _first_item(get_json(_list_url(base, site, limit=1)))
    hit = find_india_location(item)
    with _lock:
        data = _load()
        data[key] = hit or "none"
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
    terms = INDIA_TERMS if india else WORLD_TERMS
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
