"""Core domain models for Job Sentinel."""
from __future__ import annotations

import hashlib
from urllib.parse import urlsplit
from dataclasses import dataclass, field
from typing import Optional


def _canonical_url(url: str) -> str:
    """Lowercase scheme/host, drop query string, fragment and trailing slash."""
    url = (url or "").strip()
    if not url:
        return ""
    p = urlsplit(url)
    path = p.path.rstrip("/")
    return f"{p.scheme.lower()}://{p.netloc.lower()}{path}"


@dataclass
class Company:
    """A company whose careers page we monitor."""
    name: str
    ats: str                      # greenhouse | lever | ashby | smartrecruiters | workday
    slug: str                     # ATS board token / company identifier
    workday_host: Optional[str] = None   # e.g. "crowdstrike.wd5.myworkdayjobs.com"
    workday_path: Optional[str] = None   # e.g. "crowdstrikecareers"
    workday_tenant: Optional[str] = None # only when the tenant differs from the host's first part (Ribbon: host vhr-genband..., tenant vhr_genband)
    oracle_host: Optional[str] = None    # ats "oracle": e.g. "jpmc.fa.oraclecloud.com" or a branded careers host
    oracle_site: Optional[str] = None    # e.g. "CX_1001"
    oracle_location_id: Optional[str] = None   # India's location Id, if known (else discovered)
    avature_url: Optional[str] = None
    eightfold_host: Optional[str] = None    # ats "eightfold": e.g. careers.qualcomm.com
    eightfold_domain: Optional[str] = None
    sf_url: Optional[str] = None
    sf_feed_locale: Optional[str] = None   # SuccessFactors feed mode (no job table), e.g. en_US
    sf_json_locale: Optional[str] = None   # SuccessFactors JSON search (newer sites: SAP, BT, Danfoss, Worldline), e.g. en_GB
    sf_location_search: bool = True        # False: don't send locationsearch=India (Tata AutoComp lists only the city)
    phenom: Optional[dict] = None           # ats "phenom": host, path, refnum, lang, country, india, id_field
    spire2grow: Optional[dict] = None       # ats "spire2grow": workspace, link (with {id})
    jibe_host: Optional[str] = None      # ats "jibe": e.g. careers.amd.com
    jibe_job_path: Optional[str] = None  # job page prefix, e.g. /careers-home/jobs/    # ats "successfactors": site root, e.g. https://jobs.zf.com  # e.g. qualcomm.com    # ats "avature": the site's SearchJobs address
    sitemap_url: Optional[str] = None    # ats "sitemap": the company's jobs sitemap.xml
    job_data_url: Optional[str] = None   # sitemap sites whose job pages are empty: the job's JSON address, with {id}
    job_text_pattern: Optional[str] = None  # sitemap sites whose JSON-LD holds only a teaser: regex for the job's text in the page
    country: Optional[str] = None          # smartrecruiters: ISO country filter, e.g. "in" (big global boards)
    job_url_pattern: Optional[str] = None  # regex picking job URLs; may capture (?P<title>) and (?P<city>)
    enabled: bool = True
    runner: Optional[str] = None   # "github" | "pc"; default: Workday -> pc (Workday blocks GitHub's servers), rest -> github

    @property
    def where(self) -> str:
        return self.runner or ("pc" if self.ats == "workday" else "github")


@dataclass
class Job:
    """A normalized job posting from any ATS."""
    company: str
    title: str
    url: str
    location: str = ""
    description: str = ""          # plain text, HTML stripped
    posted_at: str = ""            # ISO date if available
    date_is_posting: bool = True   # False when posted_at is a "last changed" date (Greenhouse updated_at,
                                   #   sitemap <lastmod>): kept for freshness, never used to re-alert
    department: str = ""
    remote: bool = False
    source_id: str = ""            # ATS-native job id

    # Populated by the matcher
    matched_keywords: list[str] = field(default_factory=list)
    experience_note: str = ""      # e.g. "min 2 yrs" / "unspecified"
    location_note: str = ""        # e.g. "india · hybrid" / "remote · region unclear" (display only)
    score: int = 0

    @property
    def fingerprint(self) -> str:
        """Stable dedup key (v2, 2026-12-08).

        company + the ATS's own job id. Title and location are deliberately NOT
        part of the key: recruiters edit them, and the old key (which included
        them) produced repeat alerts (audit A4). If an ATS gives no id, fall back
        to the job URL without query string/fragment (tracking params rotate),
        then to the title.
        """
        company = (self.company or "").strip().lower()
        sid = (self.source_id or "").strip()
        if sid:
            basis = f"v2|{company}|id|{sid}"
        else:
            basis = f"v2|{company}|url|{_canonical_url(self.url) or (self.title or '').strip().lower()}"
        return hashlib.sha256(basis.encode("utf-8")).hexdigest()[:20]
