"""Which job system does each company use? (deeper dive for companies the finder couldn't find)

The finder only GUESSES board names on 5 systems. This opens each company's own careers page
(from Prashant's PC) and reads which job system it links to, with the exact address:
  Workday (any name, e.g. "gehc"), Oracle Cloud, Eightfold, Phenom, Avature, SuccessFactors,
  iCIMS, Taleo, BrassRing, Radancy/TalentBrew (has a sitemap -> readable now), Jobvite,
  Greenhouse, Lever, SmartRecruiters, Ashby.
It also opens up to 6 job/search links found on that page (same company), because the system
often only shows up there.

Input:  config/detect_list.txt   lines "Company | https://careers-page-1, https://careers-page-2"
Output: detect_results.md        (Claude reads it; not committed)
Limits: pages that build everything with JavaScript may not name their system -> "unknown".
"""
from __future__ import annotations

import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urljoin, urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from find_companies import probe  # noqa: E402  (one quick try, polite pacing)

SYSTEMS: list[tuple[str, re.Pattern, str]] = [
    ("workday", re.compile(r"([a-z0-9-]+)\.(wd\d+)\.myworkdayjobs\.com/(?:[a-z]{2}-[A-Z]{2}/)?([A-Za-z0-9_-]+)"), "readable"),
    ("oracle", re.compile(r"([a-z0-9-]+\.fa(?:\.[a-z0-9-]+)*\.oraclecloud\.com)/hcmUI/CandidateExperience/[a-zA-Z-]+/sites/([A-Za-z0-9_-]+)"), "needs Oracle reader"),
    ("oracle", re.compile(r"""(https?://[a-z0-9.-]+)/(?:hcmUI/CandidateExperience/)?(?:[a-z]{2}(?:-[A-Z]{2})?/)?sites/([A-Za-z0-9_-]+)(?:/(?:jobs|job/|requisitions)|/?["'\s?]|/?$)"""), "needs Oracle reader"),
    ("eightfold", re.compile(r"([a-z0-9-]+)\.eightfold\.ai"), "needs Eightfold reader"),
    ("eightfold", re.compile(r"eightfold"), "needs Eightfold reader"),
    # Phenom: the reader (src/adapters/phenom.py) needs the site's refNum, found in window.phApp in the page
    ("phenom", re.compile(r'"refNum"\s*:\s*"([A-Za-z0-9]+)"'), "readable (phenom; refNum shown)"),
    ("phenom", re.compile(r"phenompeople|cdn\.phenom|phenom-|\"phenom\""), "phenom (refNum not found: reader needs it)"),
    ("avature", re.compile(r"avature"), "needs Avature reader"),
    ("successfactors", re.compile(r"successfactors|career\d+\.sapsf|jobs\.sap\.com|rmkcdn"), "needs SuccessFactors reader"),
    ("icims", re.compile(r"([a-z0-9-]+)\.icims\.com"), "needs iCIMS reader"),
    ("taleo", re.compile(r"([a-z0-9-]+)\.taleo\.net"), "needs Taleo reader"),
    ("brassring", re.compile(r"brassring\.com"), "needs BrassRing reader"),
    ("radancy", re.compile(r"talentbrew|tbcdn\.|radancy"), "readable (sitemap)"),
    ("jobvite", re.compile(r"jobs\.jobvite\.com/([a-z0-9-]+)"), "readable (jobvite)"),
    ("comeet", re.compile(r"comeet\.com?/jobs/([a-z0-9_-]+/[0-9A-F]{2}\.[0-9A-F]{3})", re.I), "readable (comeet)"),
    ("greenhouse", re.compile(r"(?:job-)?boards(?:-api)?\.greenhouse\.io/(?:v1/boards/)?([a-z0-9]+)"), "readable"),
    ("lever", re.compile(r"jobs\.lever\.co/([a-z0-9-]+)"), "readable"),
    ("smartrecruiters", re.compile(r"(?:jobs|careers)\.smartrecruiters\.com/([A-Za-z0-9]+)"), "readable"),
    ("ashby", re.compile(r"jobs\.ashbyhq\.com/([A-Za-z0-9.-]+)"), "readable"),
]
JOB_LINK = re.compile(r"""href=["']([^"'#]+)["']""", re.I)
JOBBY = re.compile(r"job|search|opening|vacanc|career|position", re.I)


def fingerprint(html: str) -> list[tuple[str, str, str]]:
    found, seen = [], set()
    for system, pat, status in SYSTEMS:
        for m in pat.finditer(html):
            ident = "/".join(g for g in m.groups() if g) if m.groups() else ""
            if system == "workday":
                ident = f"{m.group(1)}.{m.group(2)}.myworkdayjobs.com/{m.group(3)}"
            key = (system, ident)
            if key in seen or (system in ("eightfold", "oracle") and not ident and any(s == system for s, _, _ in found)):
                continue
            seen.add(key)
            found.append((system, ident, status))
            if len([f for f in found if f[0] == system]) >= 3:
                break
    return found


def _site(url: str) -> str:
    host = urlparse(url).netloc.lower()
    parts = host.split(".")
    return ".".join(parts[-2:]) if len(parts) >= 2 else host


def detect(name: str, urls: list[str]) -> dict:
    res = {"name": name, "urls": urls, "opened": [], "found": [], "error": ""}
    pages, queue = [], list(urls)
    try:
        while queue and len(res["opened"]) < len(urls) + 6:
            url = queue.pop(0)
            if url in res["opened"]:
                continue
            html = probe("GET", url)
            res["opened"].append(url)
            if not isinstance(html, str):
                continue
            pages.append(html)
            if url in urls:      # follow job/search links from the starting pages only
                base = _site(url)
                for href in JOB_LINK.findall(html):
                    link = urljoin(url, href)
                    if link.startswith("http") and JOBBY.search(link) and link not in queue:
                        if _site(link) == base or any(p.search(link) for _, p, _ in SYSTEMS):
                            queue.append(link)
    except RuntimeError as e:
        res["error"] = str(e)
    seen = set()
    for html in pages:
        for f in fingerprint(html):
            if f[:2] not in seen:
                seen.add(f[:2])
                res["found"].append(f)
    # specific identifiers first
    res["found"].sort(key=lambda f: (not f[1], f[0]))
    return res


def read_list(path: Path) -> list[tuple[str, list[str]]]:
    out = []
    for line in path.read_text("utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "|" in line:
            name, _, urls = line.partition("|")
            out.append((name.strip(), [u.strip() for u in urls.split(",") if u.strip()]))
    return out


def report(results: list[dict]) -> str:
    md = ["# Job system detection", "", "| Company | System | Address / ID | Can the bot read it? |", "|---|---|---|---|"]
    tally: dict[str, list[str]] = {}
    for r in results:
        if not r["found"]:
            md.append(f"| {r['name']} | unknown | {'ERROR ' + r['error'] if r['error'] else 'opened: ' + ', '.join(r['opened'][:3])} | ? |")
            tally.setdefault("unknown", []).append(r["name"])
            continue
        for i, (system, ident, status) in enumerate(r["found"][:4]):
            md.append(f"| {r['name'] if i == 0 else ''} | {system} | {ident or '(name only)'} | {status} |")
        tally.setdefault(r["found"][0][0], []).append(r["name"])
    md += ["", "## Count by main system", ""]
    for system, names in sorted(tally.items(), key=lambda kv: -len(kv[1])):
        md.append(f"- **{system}** ({len(names)}): {', '.join(names)}")
    return "\n".join(md) + "\n"


def main() -> int:
    todo = read_list(ROOT / "config" / "detect_list.txt")
    print(f"Checking the careers pages of {len(todo)} companies (a few minutes)...")
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda t: detect(*t), todo))
    for r in results:
        main_sys = f"{r['found'][0][0]} {r['found'][0][1]}" if r["found"] else ("ERROR " + r["error"] if r["error"] else "unknown")
        print(f"  {r['name']:<28} {main_sys}")
    out = ROOT / "detect_results.md"
    out.write_text(report(results), "utf-8")
    print(f"\nDone. Results: {out}\nTell Claude \"detect done\".")
    return 0


if __name__ == "__main__":
    sys.exit(main())
