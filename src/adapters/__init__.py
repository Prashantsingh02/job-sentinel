"""ATS adapters. Each adapter turns one Applicant Tracking System's public API
into a stream of normalized Job objects.

Why adapters instead of scraping career-page HTML:
- HTML changes weekly and silently; JSON APIs are versioned and stable.
- APIs give structured location/department/posted-date; HTML rarely does.
- One adapter unlocks EVERY company on that ATS — adding a company is config, not code.
"""
from __future__ import annotations

from typing import Callable, Iterable

from ..models import Company, Job
from . import greenhouse, lever, ashby, smartrecruiters, workday, amazon, microsoft, sitemap, oracle, avature, eightfold, successfactors, jibe, bigtech

_REGISTRY: dict[str, Callable[[Company], Iterable[Job]]] = {
    "greenhouse": greenhouse.fetch,
    "lever": lever.fetch,
    "ashby": ashby.fetch,
    "smartrecruiters": smartrecruiters.fetch,
    "workday": workday.fetch,
    "amazon": amazon.fetch,          # custom big-tech ATS
    "microsoft": microsoft.fetch,    # custom big-tech ATS
    "sitemap": sitemap.fetch,        # company-branded careers site with a jobs sitemap.xml
    "oracle": oracle.fetch,
    "avature": avature.fetch,
    "eightfold": eightfold.fetch,
    "successfactors": successfactors.fetch,
    "jibe": jibe.fetch,
    "google": bigtech.fetch_google,  # Google careers (own system, server-rendered)
    "apple": bigtech.fetch_apple,    # Apple jobs (own system, data embedded in the page)              # Jibe careers sites (usually on iCIMS): /api/jobs feed   # SAP SuccessFactors Recruiting Marketing sites    # Eightfold careers sites (pcsx search feed)        # Avature careers sites (server-rendered SearchJobs pages)          # Oracle Recruiting Cloud (Candidate Experience) REST feed
}


def fetch_jobs(company: Company) -> list[Job]:
    fn = _REGISTRY.get(company.ats)
    if fn is None:
        raise ValueError(f"Unknown ATS '{company.ats}' for {company.name}")
    return list(fn(company))
