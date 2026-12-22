"""Git merge driver for the bot's state files, so the PC run and the GitHub run never
throw away each other's work when both save at about the same time.

Before this, both runners saved with `git pull --rebase -X theirs`, which settles a
conflict by keeping ONE side: jobs the other runner sent vanished from
sent_log.jsonl (missing from the daily digest), its seen-job IDs were lost
(repeat alerts) and its tracker.xlsx rows disappeared (an Excel file can't be merged).

This driver does a real three-way merge instead:
  state/seen_jobs.json   union of both sides' job IDs (earliest first-seen date wins; for "posted:" keys
                         the latest posting date wins);
                         an ID either side pruned stays pruned.
  state/sent_log.jsonl   every line from both sides, each once; lines either side
                         pruned stay pruned.
  tracker.xlsx           rows from both sides by Job ID, newest first; a row either
                         side deleted stays deleted.

Git calls it as:  python scripts/merge_state.py %O %A %B %P
  %O = common ancestor, %A = "ours" (result is written here), %B = "theirs", %P = path.
It is registered per clone (see .github/workflows/scrape.yml and scripts/pc/run_on_pc.bat):
  git config merge.jobsentinel-state.driver "python scripts/merge_state.py %O %A %B %P"
and selected per file in .gitattributes. A clone without that config falls back to
git's normal merge, so nothing breaks if it is missing.
Exit 0 = merged; exit 1 = could not merge (git reports a conflict).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _read_json(path: str) -> dict | None:
    try:
        data = json.loads(Path(path).read_text("utf-8") or "{}")
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def merge_seen(base: str, ours: str, theirs: str) -> str:
    o, a, b = _read_json(base), _read_json(ours), _read_json(theirs)
    if a is None and b is None:
        raise ValueError("neither side is valid JSON")
    if a is None or b is None:            # one side is broken: keep the good one
        good = a if a is not None else b
        return json.dumps(good, indent=0, sort_keys=True)
    o = o or {}
    pruned = {k for k in o if k not in a or k not in b}
    out: dict[str, str] = {}
    for side in (a, b):
        for k, v in side.items():
            if k in pruned and k in o:
                continue
            if not isinstance(v, str):
                continue
            # first-seen dates: earliest wins; "posted:<id>" posting dates: latest wins (re-alert rule)
            pick = max if k.startswith(("posted:", "listed:")) else min
            out[k] = pick(out[k], v) if k in out else v
    return json.dumps(out, indent=0, sort_keys=True)


def _lines(path: str) -> list[str]:
    try:
        text = Path(path).read_text("utf-8")
    except OSError:
        return []
    return [ln for ln in text.splitlines() if ln.strip()]


def merge_jsonl(base: str, ours: str, theirs: str) -> str:
    o, a, b = _lines(base), _lines(ours), _lines(theirs)
    a_set, b_set = set(a), set(b)
    pruned = {ln for ln in o if ln not in a_set or ln not in b_set}
    out, seen = [], set()
    for ln in a + b:
        if ln in pruned or ln in seen:
            continue
        seen.add(ln)
        out.append(ln)
    return "".join(ln + "\n" for ln in out)


def merge_tracker(base: str, ours: str, theirs: str, out_path: str) -> None:
    sys.path.insert(0, str(ROOT))
    from src import tracker  # noqa: PLC0415 — needs repo root on sys.path

    import shutil
    import tempfile

    def rows(p: str) -> list[dict]:
        path = Path(p)
        if not path.exists() or path.stat().st_size == 0:
            return []
        # Git's temp files have no extension and openpyxl insists on one. Read a copy in
        # a temp folder (so a corrupt-file backup never lands in the repo).
        with tempfile.TemporaryDirectory() as d:
            copy = Path(d) / "side.xlsx"
            shutil.copyfile(path, copy)
            return tracker._read_existing(copy)

    o, a, b = rows(base), rows(ours), rows(theirs)
    o_ids = {r["Job ID"] for r in o}
    a_ids, b_ids = {r["Job ID"] for r in a}, {r["Job ID"] for r in b}
    deleted = {i for i in o_ids if i not in a_ids or i not in b_ids}
    merged: dict[str, dict] = {}
    for r in a + b:                       # "ours" first: its version of a shared row is kept
        jid = r["Job ID"]
        if jid in deleted or jid in merged:
            continue
        merged[jid] = r
    order = sorted(merged.values(), key=lambda r: r.get("Date Found", ""), reverse=True)
    tracker._write(Path(out_path), order)


def main(argv: list[str]) -> int:
    if len(argv) != 5:
        print("usage: merge_state.py BASE OURS THEIRS PATH", file=sys.stderr)
        return 1
    base, ours, theirs, path = argv[1:]
    name = Path(path).name
    try:
        if name.endswith(".jsonl"):
            Path(ours).write_text(merge_jsonl(base, ours, theirs), "utf-8")
        elif name.endswith(".json"):
            Path(ours).write_text(merge_seen(base, ours, theirs), "utf-8")
        elif name.endswith(".xlsx"):
            # openpyxl picks the format from the file name; git's temp files have none.
            tmp = Path(ours).with_name(Path(ours).name + ".merge.xlsx")
            merge_tracker(base, ours, theirs, str(tmp))
            Path(ours).write_bytes(tmp.read_bytes())
            tmp.unlink(missing_ok=True)
        else:
            print(f"merge_state: no rule for {path}", file=sys.stderr)
            return 1
    except Exception as e:  # noqa: BLE001 — report a conflict rather than write garbage
        print(f"merge_state: could not merge {path}: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
