"""Workday audit: WHY does a company show 0 postings? Sends nothing, saves nothing to GitHub.

For each Workday company it shows the whole funnel:
  all open jobs -> India jobs -> India security-search results -> where each one was dropped
  (title not security-like / senior or sales title / location text / older than the run window)
and lists example titles for every drop reason, so a broken filter is visible at a glance.

Usage (from the repo folder):
  python scripts/audit_workday.py                 # Workday companies whose last count was 0
  python scripts/audit_workday.py --all           # every Workday company
  python scripts/audit_workday.py BlackRock Visa  # just these (names as in companies.yaml)
Writes audit_results.md in the repo folder (not uploaded; gitignored).
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.main import load_companies, pc_cutoff, PC_MARK  # noqa: E402
from src.adapters import workday as wd
from src import search_profile  # noqa: E402
from src.http_client import post_json  # noqa: E402
from src.dates import parse_posted  # noqa: E402
from src.matcher import location_ok  # noqa: E402
from src.models import Job  # noqa: E402

KEPT = "kept (would be checked)"
OLD = "older than run window"


def classify(title: str, loc: str, posted, cutoff, india_filter_on: bool) -> tuple[str, bool]:
    """(drop reason or KEPT/OLD, was_dropped_by_old_office_code_bug)."""
    if not search_profile.title_prefilter(wd._PLAUSIBLE).search(title or ""):
        return "title not security-like", False
    if any(p.search(title or "") for p in search_profile.title_excludes(wd._EXCLUDED_TITLE)):
        return "senior/sales title", False
    l = (loc or "").strip()
    old_bug = False
    if l and not wd._MULTI_LOCATION.match(l) and not location_ok(Job(company="", title=title, url="", location=l))[0]:
        if not india_filter_on:
            return "location text rejected", False
        old_bug = True                     # dropped before the 2026-12-09 fix; kept now
    if posted is not None and posted < cutoff:
        return OLD, old_bug
    return KEPT, old_bug


def audit(c, cutoff, today) -> list[str]:
    out = [f"\n## {c.name}  ({c.workday_host}/{c.workday_path})"]
    host, tenant, path = wd._endpoint(c)
    url = f"https://{host}/wday/cxs/{tenant}/{path}/jobs"
    try:
        allj = wd._wd_call(post_json, url, {"appliedFacets": {}, "limit": 1, "offset": 0, "searchText": ""})
        india = wd._india_filter(c, url, tenant)
        facets = {india["param"]: list(india["ids"])} if india else {}
        out.append(f"- all open jobs: {allj.get('total')}")
        if india:
            ind = wd._wd_call(post_json, url, {"appliedFacets": facets, "limit": 1, "offset": 0, "searchText": ""})
            out.append(f"- India filter: {india['param']} ({len(india['ids'])} value(s)) -> India jobs: {ind.get('total')}")
        else:
            out.append("- India filter: NONE found (bot searches worldwide and filters by location text)")
        terms = search_profile.terms(wd.INDIA_SEARCH_TERMS) if india else search_profile.terms(wd.SEARCH_TERMS, worldwide=True)
        seen, reasons, examples, kept_any_age, bug_hits = set(), Counter(), defaultdict(list), 0, 0
        for term in terms:
            offset, hits = 0, None
            for _ in range(wd.MAX_PAGES_PER_TERM):
                data = wd._wd_call(post_json, url, {"appliedFacets": facets, "limit": wd.LIMIT,
                                                     "offset": offset, "searchText": term})
                if hits is None:
                    hits = data.get("total")
                posts = data.get("jobPostings") or []
                for p in posts:
                    jid = p.get("externalPath") or (p.get("bulletFields") or [""])[0]
                    if not jid or jid in seen:
                        continue
                    seen.add(jid)
                    title, loc, raw = (p.get("title") or "").strip(), p.get("locationsText", "") or "", p.get("postedOn", "")
                    r, bug = classify(title, loc, parse_posted(raw, today), cutoff, bool(india))
                    reasons[r] += 1
                    if bug:
                        bug_hits += 1
                        if len(examples["(old office-code bug)"]) < 6:
                            examples["(old office-code bug)"].append(f"{title} | {loc} | {raw}")
                    if r in (KEPT, OLD):
                        kept_any_age += 1
                    if len(examples[r]) < 6:
                        examples[r].append(f"{title} | {loc} | {raw}")
                offset += wd.LIMIT
                if not posts or offset >= int(hits or 0):
                    break
            out.append(f"- search '{term}': {hits} results")
        out.append(f"- unique results: {len(seen)}; dropped by the old office-code bug (now fixed): "
                   f"{bug_hits}; would be checked now: {reasons[KEPT]}; "
                   f"security India jobs of ANY age: {kept_any_age}")
        for r, n in [*reasons.most_common(), ("(old office-code bug)", bug_hits)]:
            if not n:
                continue
            out.append(f"  - {r}: {n}")
            for e in examples[r]:
                out.append(f"      e.g. {e}")
    except Exception as e:  # noqa: BLE001
        out.append(f"- ERROR: {type(e).__name__}: {str(e)[:200]}")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    wd.configure_for_pc()
    comps = [c for c in load_companies() if c.ats == "workday" and c.enabled]
    if a.names:
        want = {n.lower() for n in a.names}
        comps = [c for c in comps if c.name.lower() in want]
    elif not a.all:
        health = json.loads((ROOT / "state" / "health.json").read_text("utf-8"))
        comps = [c for c in comps if (health.get(c.name) or {}).get("last_count", 1) == 0]
    now = datetime.now(timezone.utc)
    mark = PC_MARK.read_text("utf-8") if PC_MARK.exists() else ""
    cutoff = pc_cutoff(now, mark)
    lines = [f"# Workday audit {now:%Y-%m-%d %H:%M} UTC - {len(comps)} companies - run window starts {cutoff}"]
    print(lines[0] + "\nChecking... (about 5-10 minutes)", flush=True)
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=8) as pool:      # same pacing as the real PC run
        results = list(pool.map(lambda c: audit(c, cutoff, now.date()), comps))
    for i, (c, r) in enumerate(zip(comps, results), 1):
        lines += r
    (ROOT / "audit_results.md").write_text("\n".join(lines) + "\n", "utf-8")
    print("\nDone. Results saved to audit_results.md in the repo folder.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
