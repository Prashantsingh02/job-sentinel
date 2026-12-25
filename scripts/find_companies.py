"""Company finder: given company NAMES, find their public job boards automatically.

Replaces asking an AI to look up job-board addresses (Gemini invented/garbled IDs and could
not handle 50 at a time). Run it on Prashant's PC (Workday blocks GitHub's servers):
    scripts/pc/find_companies_on_pc.bat          (reads config/find_list.txt)

For each name it tries likely board names ("paypal", "pay-pal", ...) on:
  Greenhouse, Lever, Ashby, SmartRecruiters  -> public JSON job lists
  Workday  -> <name>.wd1/3/5/12/103/108.myworkdayjobs.com/robots.txt names the job sites,
              then a few searches per site give total jobs, India jobs and India jobs with a
              security TITLE (Workday's own search also matches jobs that only mention security)
A hit counts only if it has India jobs. Output: finder_results.md (table + ready-made
candidates.yaml entries). Claude checks every hit before anything is added.
Not findable this way: Oracle, Eightfold, Avature, Phenom, iCIMS, own systems.
"""
from __future__ import annotations

import argparse
import re
import sys
import threading
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src.adapters.workday import INDIA_PLACE, find_india_facet  # noqa: E402

SECURITY = re.compile(r"secur|cyber|\bsoc\b|vulnerab|threat|\biam\b|identity|sase|zero trust", re.I)
STOP = {"inc", "corp", "corporation", "group", "company", "co", "the", "plc", "ltd", "limited", "holdings",
        "technologies", "technology", "us", "and", "llc", "sa", "ag", "se", "nv", "of"}
WD_NUMBERS = [1, 3, 5, 12, 103, 108, 115, 501, 503]   # wd115 (Comcast), wd501 seen 2026-12-08
WD_BOARD = re.compile(r"[\w-]+\.wd\d+\.myworkdayjobs\.com/[\w-]+")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) JobSentinel-finder (personal job alerts)"
HOST_GAP_S, GLOBAL_GAP_S = 2.0, 0.3
SEARCHES, SEARCH_PAGES, SHOWN = ("security", "cyber", "SOC", "identity"), 5, 10   # pages of 20 per search
_lock = threading.Lock()
_last: dict[str, float] = {"*": 0.0}


def _wait(host: str) -> None:
    while True:
        with _lock:
            now = time.monotonic()
            need = max(HOST_GAP_S - (now - _last.get(host, 0.0)), GLOBAL_GAP_S - (now - _last["*"]))
            if need <= 0:
                _last[host] = _last["*"] = now
                return
        time.sleep(need)


def probe(method: str, url: str, **kw):
    """ONE quick try. Returns parsed JSON / text, or None (missing, error). Raises on 429."""
    host = re.sub(r"^https?://([^/]+).*", r"\1", url)
    _wait(host)
    try:
        r = requests.request(method, url, headers={"User-Agent": UA}, timeout=12, **kw)
    except requests.RequestException:
        return None
    if r.status_code == 429:
        raise RuntimeError(f"rate limited (429) by {host}")
    if r.status_code != 200:
        return None
    try:
        return r.json()
    except ValueError:
        return r.text


def slugs(name: str, aliases: list[str] | None = None) -> list[str]:
    """Likely board names for a company, best first (max 5)."""
    clean = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()   # Société -> Societe
    clean = clean.replace("&", "").replace("'", "").replace("\u2019", "")     # AT&T -> att, Lowe's -> lowes
    paren = re.findall(r"\(([^)]*)\)", clean)
    words = [w for w in re.findall(r"[a-z0-9]+", re.sub(r"\([^)]*\)", " ", clean).lower()) if w not in STOP]
    out = list(aliases or [])
    if words:
        out += ["".join(words), "-".join(words), words[0], "".join(words[:2])]
    for p in paren:
        pw = [w for w in re.findall(r"[a-z0-9]+", p.lower()) if w not in STOP]
        if pw:
            out.append("".join(pw))
    seen, res = set(), []
    for s in out:
        s = s.strip().lower()
        full = "".join(words)
        if len(s) < 3 and s != full and s not in [a.lower() for a in aliases or []]:
            continue                                   # "t", "at": would match random boards
        is_alias = s in [a.lower() for a in aliases or []]
        if s and s not in seen and (s not in STOP or is_alias):
            seen.add(s)
            res.append(s)
    return res[:5]


def _summary(ats, slug, items, extra=None):
    """items: [(title, location)]. Returns a hit dict or None if no India jobs."""
    india = [(t, l) for t, l in items if INDIA_PLACE.search(l or "")]
    if not india:
        return None
    sec = [t for t, _ in india if SECURITY.search(t or "")]
    hit = {"ats": ats, "slug": slug, "total": len(items), "india": len(india), "india_security": len(sec),
           "examples": (sec or [t for t, _ in india])[:SHOWN]}
    hit.update(extra or {})
    return hit


def try_greenhouse(s):
    d = probe("GET", f"https://boards-api.greenhouse.io/v1/boards/{s}/jobs")
    if not isinstance(d, dict) or not d.get("jobs"):
        return None
    meta = probe("GET", f"https://boards-api.greenhouse.io/v1/boards/{s}")
    items = [(j.get("title", ""), (j.get("location") or {}).get("name", "")) for j in d["jobs"]]
    return _summary("greenhouse", s, items, {"board_name": (meta or {}).get("name", "") if isinstance(meta, dict) else ""})


def try_lever(s):
    d = probe("GET", f"https://api.lever.co/v0/postings/{s}", params={"mode": "json"})
    if not isinstance(d, list) or not d:
        return None
    items = [(j.get("text", ""), " | ".join([(j.get("categories") or {}).get("location") or ""]
                                            + list((j.get("categories") or {}).get("allLocations") or []))) for j in d]
    return _summary("lever", s, items)


def try_ashby(s):
    d = probe("GET", f"https://api.ashbyhq.com/posting-api/job-board/{s}", params={"includeCompensation": "false"})
    if not isinstance(d, dict) or not d.get("jobs"):
        return None
    items = [(j.get("title", ""), " | ".join([j.get("location") or ""] +
                                             [x.get("location", "") for x in j.get("secondaryLocations") or []]))
             for j in d["jobs"]]
    return _summary("ashby", s, items)


def try_smartrecruiters(s):
    d = probe("GET", f"https://api.smartrecruiters.com/v1/companies/{s}/postings", params={"limit": 100, "country": "in"})
    if not isinstance(d, dict) or not d.get("totalFound"):
        return None
    items = [(j.get("name", ""), "India " + str((j.get("location") or {}).get("city", ""))) for j in d.get("content") or []]
    hit = _summary("smartrecruiters", s, items, {"country": "in"})
    if hit:
        hit["india"] = int(d["totalFound"])
    return hit


def _workday_security_titles(url, facets):
    """(India job titles that look like security roles, note). The note is set when the count may be too low:
    a search failed, or it had more hits than were read. Job paths keep two jobs with one title apart."""
    found, note = {}, ""
    for term in SEARCHES:
        for page in range(SEARCH_PAGES):
            body = {"appliedFacets": facets, "limit": 20, "offset": page * 20, "searchText": term}
            try:
                d = probe("POST", url, json=body) or probe("POST", url, json=body)       # one retry
            except RuntimeError:                       # rate limited: keep what was found, stop asking
                return list(found.values()), "incomplete: rate limited"
            if not isinstance(d, dict) or "jobPostings" not in d:
                note = "incomplete: a search failed"
                break
            posts = d["jobPostings"] or []
            for p in posts:
                if SECURITY.search(p.get("title") or ""):
                    found[p.get("externalPath") or p["title"]] = p["title"]
            if len(posts) < 20:
                break
        else:
            note = note or "at least: more hits than were read"
    return list(found.values()), note


def read_workday(host: str, site: str) -> dict | None:
    """One Workday board: a hit dict, or None when it can't be read or has no India jobs."""
    s = host.split(".")[0]
    url = f"https://{host}/wday/cxs/{s}/{site}/jobs"
    body = {"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": ""}
    d = probe("POST", url, json=body)
    if not isinstance(d, dict):
        return None
    india = find_india_facet(d)
    if not india:
        return None
    facets = {india["param"]: india["ids"]}
    di = probe("POST", url, json={**body, "appliedFacets": facets})
    n_india = int((di or {}).get("total", 0)) if isinstance(di, dict) else 0
    if not n_india:
        return None
    sec, note = _workday_security_titles(url, facets)
    return {"ats": "workday", "slug": s, "workday_host": host, "workday_path": site,
            "total": int(d.get("total", 0)), "india": n_india,
            "india_security": len(sec), "examples": sec[:SHOWN], "note": note}


def try_workday(s):
    hits = []
    for n in WD_NUMBERS:
        host = f"{s}.wd{n}.myworkdayjobs.com"
        robots = probe("GET", f"https://{host}/robots.txt")
        if not isinstance(robots, str):
            continue
        sites = []
        for site in re.findall(r"Sitemap:\s*https?://[^/\s]+/([^/\s]+)/siteMap\.xml", robots, re.I):
            if site not in sites:
                sites.append(site)
        for site in sites[:4]:
            hit = read_workday(host, site)
            if hit:
                hits.append(hit)
        if sites:
            break          # tenant found on this wdN; other wdN numbers won't have it
    return hits


TRIES = [try_greenhouse, try_lever, try_ashby, try_smartrecruiters]


def find(name: str, aliases: list[str] | None = None, workday_only: bool = False) -> dict:
    # An exact Workday board ("acme.wd1.myworkdayjobs.com/Careers", from a real job link) is read as it is, no guessing.
    exact = [a for a in aliases or [] if WD_BOARD.fullmatch(a)]
    if exact:
        res = {"name": name, "hits": [], "tried": exact, "error": ""}
        try:
            res["hits"] = [h for h in (read_workday(*a.split("/")) for a in exact) if h]
        except RuntimeError as e:
            res["error"] = str(e)
        return res
    res = {"name": name, "hits": [], "tried": slugs(name, aliases), "error": ""}
    try:
        for s in res["tried"]:
            for t in () if workday_only else TRIES:
                h = t(s)
                if h:
                    res["hits"].append(h)
        for s in res["tried"][:3]:          # Workday: 6 servers per guess, so only the 3 best guesses
            res["hits"] += try_workday(s)
            if any(h["ats"] == "workday" for h in res["hits"]):
                break
    except RuntimeError as e:
        res["error"] = str(e)
    res["hits"].sort(key=lambda h: (-h["india_security"], -h["india"]))
    return res


def read_list(path: Path) -> list[tuple[str, list[str]]]:
    out = []
    for line in path.read_text("utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, _, al = line.partition("|")
        out.append((name.strip(), [a.strip() for a in al.split(",") if a.strip()]))
    return out


def yaml_entry(name: str, h: dict) -> str:
    lines = [f"  - name: {name}", f"    ats: {h['ats']}", f"    slug: {h['slug']}"]
    if h["ats"] == "workday":
        lines += [f"    workday_host: {h['workday_host']}", f"    workday_path: '{h['workday_path']}'"]   # '001' stays text
    if h.get("country"):
        lines.append(f"    country: {h['country']}")
    return "\n".join(lines)


def report(results: list[dict]) -> str:
    md = ["# Company finder results", "",
          "| Company | Found on | Board | Total jobs | India | India security | Examples |",
          "|---|---|---|---|---|---|---|"]
    entries, missing = [], []
    for r in results:
        if not r["hits"]:
            missing.append(f"{r['name']}" + (f" ({r['error']})" if r["error"] else f" (tried: {', '.join(r['tried'])})"))
            continue
        for i, h in enumerate(r["hits"]):
            board = f"{h['workday_host']}/{h['workday_path']}" if h["ats"] == "workday" else h["slug"]
            if h.get("board_name"):
                board += f" (\"{h['board_name']}\")"
            count = f"{h['india_security']}" + (f" ({h['note']})" if h.get("note") else "")
            examples = " / ".join(h["examples"]).replace("|", "-")[:600]      # "|" in a title would break the table
            md.append(f"| {r['name'] if i == 0 else ''} | {h['ats']} | {board} | {h['total']} | {h['india']} | "
                      f"{count} | {examples} |")
        entries.append(yaml_entry(r["name"], r["hits"][0]))
    md += ["", f"## Not found ({len(missing)})", ""] + [f"- {m}" for m in missing]
    md += ["", "## candidates.yaml entries (best hit per company; Claude checks before use)", "", "```yaml",
           *entries, "```", ""]
    return "\n".join(md)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", default=str(ROOT / "config" / "find_list.txt"))
    ap.add_argument("--out", default=str(ROOT / "finder_results.md"))
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    todo = read_list(Path(args.list))
    workday_only = "#! workday-only" in Path(args.list).read_text("utf-8")     # the other systems were checked already
    print(f"Looking for {len(todo)} companies (about 1-3 minutes each, {args.workers} at a time)...")
    results: list[dict] = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for r in pool.map(lambda t: find(*t, workday_only=workday_only), todo):
            best = r["hits"][0] if r["hits"] else None
            print(f"  {r['name']:<40} " + (f"{best['ats']:<15} India {best['india']:>4} | security {best['india_security']}"
                                           if best else ("ERROR " + r["error"] if r["error"] else "not found")))
            results.append(r)
            Path(args.out).write_text(report(results), "utf-8")       # saved after every company: a stopped run keeps its results
    Path(args.out).write_text(report(results), "utf-8")
    print(f"\nDone: {sum(1 for r in results if r['hits'])} of {len(results)} found. Results: {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
