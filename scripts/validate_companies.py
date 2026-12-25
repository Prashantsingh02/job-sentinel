#!/usr/bin/env python3
"""Check that company job-board addresses work, from wherever this runs.

    python scripts/validate_companies.py               # enabled companies in config/companies.yaml
    python scripts/validate_companies.py --candidates  # proposed companies in config/candidates.yaml
    python scripts/validate_companies.py --all --candidates

On GitHub: Actions → Job Sentinel → Run workflow → tick "validate". (Claude's workspace
can't reach job sites, so live checks run on GitHub's servers, where the bot runs.)

For every company it prints OK/FAIL, the number of postings, and 3 sample titles, so a
human can confirm the board really belongs to that company (a wrong slug can point to
a different company's board).
Workday is probed with ONE search request (fast, avoids rate limits).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.adapters import fetch_jobs                  # noqa: E402
from src.adapters.workday import _wd_call            # noqa: E402
from src.http_client import post_json                # noqa: E402
from src.models import Company                       # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def _load(path: Path, only_enabled: bool) -> list[Company]:
    raw = yaml.safe_load(path.read_text("utf-8")) or {}
    out = []
    for c in raw.get("companies", []) or []:
        comp = Company(name=c["name"], ats=c["ats"], slug=c.get("slug", ""),
                       workday_host=c.get("workday_host"), workday_path=c.get("workday_path"), workday_tenant=c.get("workday_tenant"),
                       sitemap_url=c.get("sitemap_url"), job_data_url=c.get("job_data_url"), job_text_pattern=c.get("job_text_pattern"), job_url_pattern=c.get("job_url_pattern"), country=c.get("country"), runner=c.get("runner"), oracle_host=c.get("oracle_host"), oracle_site=c.get("oracle_site"), oracle_location_id=c.get("oracle_location_id"), avature_url=c.get("avature_url"), eightfold_host=c.get("eightfold_host"), eightfold_domain=c.get("eightfold_domain"), sf_url=c.get("sf_url"), sf_feed_locale=c.get("sf_feed_locale"), sf_json_locale=c.get("sf_json_locale"), sf_location_search=c.get("sf_location_search", True), jibe_host=c.get("jibe_host"), jibe_job_path=c.get("jibe_job_path"), phenom=c.get("phenom"), spire2grow=c.get("spire2grow"),
                       enabled=c.get("enabled", True))
        if comp.enabled or not only_enabled:
            out.append(comp)
    return out


def probe(c: Company) -> tuple[int, list[str]]:
    """Return (postings_count, sample_titles). Raises on failure."""
    if c.ats == "workday":
        host, path = (c.workday_host or "").strip("/"), (c.workday_path or "").strip("/")
        tenant = (c.workday_tenant or "").strip() or host.split(".")[0]
        # Same global throttle as the real scan (Workday rate-limits across tenants).
        data = _wd_call(post_json, f"https://{host}/wday/cxs/{tenant}/{path}/jobs",
                        {"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": ""})
        posts = data.get("jobPostings") or []
        return int(data.get("total") or len(posts)), [p.get("title", "") for p in posts[:3]]
    if c.ats == "sitemap":   # sitemap only: don't open job pages during validation
        from src.adapters.sitemap import list_job_urls, slug_to_text
        found = list_job_urls(c)
        return len(found), [f"{slug_to_text(g.get('title') or u.rstrip('/').rsplit('/', 1)[-1])}"
                            + (f" ({slug_to_text(g['city'])})" if g.get("city") else "") for u, _, g in found[:3]]
    jobs = list(fetch_jobs(c))
    return len(jobs), [j.title for j in jobs[:3]]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidates", action="store_true", help="check config/candidates.yaml")
    ap.add_argument("--all", action="store_true", help="also check enabled companies in config/companies.yaml")
    ap.add_argument("--where", choices=["github", "pc"], default=None,
                    help="only companies that run there (pc = Workday + others that block GitHub)")
    args = ap.parse_args()

    groups = []
    if args.all or not args.candidates:
        groups.append(("ENABLED COMPANIES", _load(ROOT / "config" / "companies.yaml", only_enabled=True)))
    if args.candidates:
        groups.append(("CANDIDATES", _load(ROOT / "config" / "candidates.yaml", only_enabled=False)))

    if args.where:
        groups = [(f"{label} on {args.where}", [c for c in cs if c.where == args.where]) for label, cs in groups]
        if args.where == "pc":
            from src.adapters import workday as _wd
            _wd.configure_for_pc()

    bad = 0
    for label, companies in groups:
        print(f"\n===== {label} ({len(companies)}) =====")
        for c in companies:
            ident = (f"{c.workday_host}/{c.workday_path}" if c.ats == "workday"
                     else f"{c.oracle_host}/{c.oracle_site}" if c.ats == "oracle" else c.slug)
            try:
                n, titles = probe(c)
                status = "OK  " if n > 0 else "ZERO"
                if n == 0:
                    bad += 1
                print(f"{status} {c.name:<26} {c.ats}:{ident} | {n} postings | e.g. {' / '.join(titles)}")
            except Exception as e:  # noqa: BLE001
                bad += 1
                print(f"FAIL {c.name:<26} {c.ats}:{ident} | {str(e)[:160]}")
    print(f"\n{bad} problem(s)." if bad else "\nAll OK.")
    return 0   # informational: never fail the workflow


if __name__ == "__main__":
    sys.exit(main())
