#!/usr/bin/env python3
"""Workday diagnosis: WHY does Workday answer 429 to the bot on GitHub?

For each Workday board (companies.yaml + candidates.yaml) it sends exactly two search
requests, 6 seconds apart, and prints the HTTP status of each:
  A = the bot's current request style (user agent ends in "JobSentinel/1.0")
  B = the request a normal browser on the careers page sends (same Chrome user agent
      WITHOUT the JobSentinel tag, plus Origin / Referer / Accept-Language / Content-Type)
It also reports the board's "India" country filter id, if the board offers one, so the
scan could ask only for India jobs (far fewer requests).

Reading:  A=429 and B=200 on most boards -> Workday is rejecting how the bot LOOKS.
          A=429 and B=429                -> Workday is limiting GitHub's servers (IP).
          A=200 and B=200                -> no block right now; volume was the problem.
Two requests per board, 6s apart: deliberately gentle. Sends nothing to Telegram, saves nothing.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parent.parent
CHROME = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
BOT = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/124.0 Safari/537.36 JobSentinel/1.0")
GAP = 6.0
BODY = {"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": ""}


TENANTS: dict[str, str] = {}   # boards whose tenant differs from the host's first part (Ribbon, Magna)


def boards() -> list[tuple[str, str, str]]:
    out, seen = [], set()
    for f in ("companies.yaml", "candidates.yaml"):
        p = ROOT / "config" / f
        if not p.exists():
            continue
        for c in (yaml.safe_load(p.read_text("utf-8")) or {}).get("companies", []) or []:
            if c.get("ats") == "workday" and c.get("workday_host") and c["name"] not in seen:
                seen.add(c["name"])
                out.append((c["name"], c["workday_host"].strip("/"), c["workday_path"].strip("/")))
                if c.get("workday_tenant"):
                    TENANTS[c["name"]] = str(c["workday_tenant"]).strip()
    return out


def india_facet(data: dict) -> str:
    """Find the India value id in any country/location facet of the search response."""
    for f in data.get("facets") or []:
        param = f.get("facetParameter", "")
        for v in f.get("values") or []:
            for vv in ([v] + (v.get("values") or [])):   # some boards nest values one level deeper
                if str(vv.get("descriptor", "")).strip().lower() == "india":
                    return f"{param}={vv.get('id')} ({vv.get('count')} jobs)"
    return "-"


def main() -> int:
    rows = []
    for name, host, path in boards():
        tenant = TENANTS.get(name) or host.split(".")[0]
        url = f"https://{host}/wday/cxs/{tenant}/{path}/jobs"
        res = {}
        for label, headers in (
            ("A", {"User-Agent": BOT, "Accept": "application/json"}),
            ("B", {"User-Agent": CHROME, "Accept": "application/json", "Content-Type": "application/json",
                   "Accept-Language": "en-US", "Origin": f"https://{host}",
                   "Referer": f"https://{host}/en-US/{path}"}),
        ):
            try:
                r = requests.post(url, json=BODY, headers=headers, timeout=25)
                res[label] = r.status_code
                if r.status_code == 200 and "facet" not in res:
                    data = r.json()
                    res["total"] = data.get("total")
                    res["facet"] = india_facet(data)
            except Exception as e:  # noqa: BLE001
                res[label] = f"ERR {type(e).__name__}"
            time.sleep(GAP)
        rows.append((name, res))
        print(f"{name:<26} A={res.get('A')}  B={res.get('B')}  total={res.get('total', '-')}  "
              f"India filter: {res.get('facet', '-')}", flush=True)

    a429 = sum(1 for _, r in rows if r.get("A") == 429)
    b429 = sum(1 for _, r in rows if r.get("B") == 429)
    b200 = sum(1 for _, r in rows if r.get("B") == 200)
    print(f"\nSUMMARY: {len(rows)} boards | A(bot style) 429: {a429} | B(browser style) 429: {b429} | B OK: {b200}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
