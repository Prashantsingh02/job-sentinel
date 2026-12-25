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
from . import greenhouse, lever, ashby, smartrecruiters, workday, amazon, microsoft, sitemap, oracle, avature, eightfold, successfactors, jibe, bigtech, phenom, spire2grow, comeet, jobvite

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
    "spire2grow": spire2grow.fetch,  # Spire2Grow careers sites: GET requisition/_search (2026-12-22)
    "phenom": phenom.fetch,          # Phenom careers sites: POST /widgets refineSearch (2026-12-22)
    "comeet": comeet.fetch,          # Comeet careers pages: job data embedded in one page (2026-12-25)
    "jobvite": jobvite.fetch,        # Jobvite careers pages: search list + job pages (2026-12-25)
    "google": bigtech.fetch_google,  # Google careers (own system, server-rendered)
    "apple": bigtech.fetch_apple,    # Apple jobs (own system, data embedded in the page)              # Jibe careers sites (usually on iCIMS): /api/jobs feed   # SAP SuccessFactors Recruiting Marketing sites    # Eightfold careers sites (pcsx search feed)        # Avature careers sites (server-rendered SearchJobs pages)          # Oracle Recruiting Cloud (Candidate Experience) REST feed
}


# Postings each company's board LISTED in its last scan, before India/date filters, for the
# per-company health check. Adapters that yield only filtered jobs (Workday, Avature) report it
# here; otherwise a board with plenty of jobs but none in the run window read as "0 postings"
# and was alerted as silent (NVIDIA, CrowdStrike, Intel on PC runs, 2026-12).
LISTED: dict[str, int] = {}


def note_listed(company: Company, count: int) -> None:
    LISTED[company.name] = max(LISTED.get(company.name, 0), count)


def listed_count(company: Company, yielded: int) -> int:
    """Postings the board listed this scan (at least the jobs the adapter yielded)."""
    return max(yielded, LISTED.pop(company.name, 0))


class PartialScanError(RuntimeError):
    """A reader failed after yielding usable postings."""

    def __init__(self, jobs: list[Job], cause: Exception):
        super().__init__(str(cause) or type(cause).__name__)
        self.jobs = jobs


def fetch_jobs(company: Company) -> list[Job]:
    fn = _REGISTRY.get(company.ats)
    if fn is None:
        raise ValueError(f"Unknown ATS '{company.ats}' for {company.name}")
    jobs: list[Job] = []
    try:
        jobs.extend(fn(company))
    except Exception as exc:
        if jobs:
            raise PartialScanError(jobs, exc) from exc
        raise
    return jobs
