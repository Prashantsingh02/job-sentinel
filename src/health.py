"""Track per-company job fetch health across runs and format Telegram alerts."""

from __future__ import annotations

import datetime
import html
import json
import logging
import os
import pathlib
import tempfile
from zoneinfo import ZoneInfo

logger = logging.getLogger("health")

IST = ZoneInfo("Asia/Kolkata")
MAX_ERROR_LEN = 200

HEADER_LINE = "⚠️ <b>Job Sentinel health check</b>"
FOOTER_LINE = "Check config/companies.yaml or run scripts/validate_companies.py"


def _default_entry() -> dict:
    """Return a fresh default health entry for a company."""
    return {
        "consecutive_failures": 0,
        "consecutive_zero": 0,
        "last_count": None,
        "last_ok": None,
        "last_error": "",
        "last_alerted": None,
    }


def _normalize_entry(entry: dict) -> dict:
    """Return a normalized entry dict containing all required keys with defaults.

    Claude 2026-12-08: counters are coerced to int so a hand-edited file with
    "consecutive_failures": "3" can't crash a run (TypeError on += 1).
    """
    defaults = _default_entry()
    out = {key: entry.get(key, default) for key, default in defaults.items()}
    for key in ("consecutive_failures", "consecutive_zero"):
        try:
            out[key] = max(0, int(out[key] or 0))
        except (TypeError, ValueError):
            out[key] = 0
    if out["last_error"] is None:
        out["last_error"] = ""
    return out


def _to_ist(dt: datetime.datetime) -> datetime.datetime:
    """Convert a naive (assumed UTC) or timezone-aware datetime to IST."""
    if dt.tzinfo is None or dt.tzinfo.utcoffset(dt) is None:
        dt = dt.replace(tzinfo=datetime.timezone.utc)
    return dt.astimezone(IST)


def _truncate_error(error: str, max_chars: int = MAX_ERROR_LEN) -> str:
    """Truncate an error message to at most max_chars, appending '…' if cut."""
    if len(error) <= max_chars:
        return error
    return error[: max_chars - 1] + "…"


def load_state(path: str | pathlib.Path) -> dict:
    """Load health state from JSON, returning {} on missing or invalid files."""
    file_path = pathlib.Path(path)
    if not file_path.exists():
        return {}

    try:
        raw_text = file_path.read_text(encoding="utf-8")
        data = json.loads(raw_text)
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("Failed to load health state from %s: %s", file_path, exc)
        return {}

    if not isinstance(data, dict):
        logger.warning(
            "Health state root in %s is %s, expected dict; resetting to empty state",
            file_path,
            type(data).__name__,
        )
        return {}

    cleaned: dict[str, dict] = {}
    for company, entry in data.items():
        if not isinstance(entry, dict):
            logger.warning(
                "Dropping non-dict health entry for company %r in %s",
                company,
                file_path,
            )
            continue
        cleaned[str(company)] = _normalize_entry(entry)

    return cleaned


def save_state(path: str | pathlib.Path, state: dict) -> None:
    """Atomically write health state as pretty-printed UTF-8 JSON."""
    file_path = pathlib.Path(path)
    file_path.parent.mkdir(parents=True, exist_ok=True)

    payload = json.dumps(state, indent=2, sort_keys=True, ensure_ascii=False) + "\n"

    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=file_path.parent,
            prefix=f".{file_path.name}.",
            suffix=".tmp",
            delete=False,
        ) as tmp_file:
            tmp_path = tmp_file.name
            tmp_file.write(payload)
        os.replace(tmp_path, file_path)
    except Exception:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise


def record_run(
    state: dict,
    results: dict[str, tuple[int, str]],
    all_companies: list[str],
    run_at: datetime.datetime,
) -> dict:
    """Update health state in-place from one run's results and return state."""
    ist_stamp = _to_ist(run_at).strftime("%Y-%m-%d %H:%M")
    active_companies = set(all_companies)

    for company in list(state.keys()):
        if company not in active_companies:
            del state[company]

    for company in all_companies:
        if company not in state or not isinstance(state[company], dict):
            state[company] = _default_entry()
        else:
            state[company] = _normalize_entry(state[company])

    for company, (count, error_message) in results.items():
        if company not in active_companies:
            continue

        entry = state[company]
        if error_message:
            entry["consecutive_failures"] += 1
            entry["last_error"] = error_message
        elif count == 0:
            entry["consecutive_failures"] = 0
            entry["last_error"] = ""
            entry["consecutive_zero"] += 1
            entry["last_count"] = 0
        else:
            entry["consecutive_failures"] = 0
            entry["consecutive_zero"] = 0
            entry["last_error"] = ""
            entry["last_count"] = count
            entry["last_ok"] = ist_stamp

    return state


def problems(
    state: dict,
    fail_threshold: int = 3,
    zero_threshold: int = 6,
) -> list[dict]:
    """Return sorted list of companies exceeding failure or zero-posting thresholds."""
    found: list[dict] = []

    for company, entry in state.items():
        if not isinstance(entry, dict):
            continue

        failures = entry.get("consecutive_failures", 0) or 0
        zeros = entry.get("consecutive_zero", 0) or 0

        if failures >= fail_threshold:
            found.append(
                {
                    "company": company,
                    "kind": "failing",
                    "runs": failures,
                    "last_error": entry.get("last_error", "") or "",
                    "last_ok": entry.get("last_ok"),
                }
            )
        elif zeros >= zero_threshold:
            found.append(
                {
                    "company": company,
                    "kind": "empty",
                    "runs": zeros,
                    "last_error": entry.get("last_error", "") or "",
                    "last_ok": entry.get("last_ok"),
                }
            )

    found.sort(
        key=lambda item: (
            0 if item["kind"] == "failing" else 1,
            -item["runs"],
            item["company"].lower(),
        )
    )
    return found


def report_rows(state: dict, fail_threshold: int = 3, zero_threshold: int = 6) -> list[dict]:
    """Companies to list in the daily digest's "Company health" sheet: failing, 0 postings for
    zero_threshold+ runs in a row, or no postings ever seen. Worst first. (Rajat 2026-12-09)"""
    rows = []
    for company, entry in state.items():
        if not isinstance(entry, dict):
            continue
        e = _normalize_entry(entry)
        if e["consecutive_failures"] >= fail_threshold:
            status = f"failing {e['consecutive_failures']} runs in a row"
        elif e["consecutive_zero"] >= zero_threshold:
            status = f"0 postings for {e['consecutive_zero']} runs in a row"
        elif e["last_ok"] is None and (e["consecutive_zero"] or e["consecutive_failures"]):
            status = "no postings seen yet"
        else:
            continue
        rows.append({"company": company, "status": status, "zero_runs": e["consecutive_zero"],
                     "failed_runs": e["consecutive_failures"], "last_ok": e["last_ok"] or "never",
                     "last_error": _truncate_error(e["last_error"] or "")})
    rows.sort(key=lambda r: (-r["failed_runs"], -r["zero_runs"], r["company"].lower()))
    return rows


def due_for_alert(
    state: dict,
    items: list[dict],
    today: datetime.date,
) -> list[dict]:
    """Filter problem items to those not yet alerted on the given IST date."""
    today_str = today.isoformat()
    due: list[dict] = []
    for item in items:
        entry = state.get(item["company"])
        last_alerted = entry.get("last_alerted") if isinstance(entry, dict) else None
        if last_alerted != today_str:
            due.append(item)
    return due


def mark_alerted(
    state: dict,
    items: list[dict],
    today: datetime.date,
) -> None:
    """Record today's IST date as last_alerted for each alerted company."""
    today_str = today.isoformat()
    for item in items:
        company = item["company"]
        if company not in state or not isinstance(state[company], dict):
            state[company] = _default_entry()
        state[company]["last_alerted"] = today_str


def format_health_message(items: list[dict], max_len: int = 4000) -> str:
    """Format problem items into a Telegram HTML message within max_len."""
    if not items:
        return ""

    item_lines: list[str] = []
    for item in items:
        company = html.escape(str(item["company"]), quote=False)
        runs = item["runs"]
        if item["kind"] == "failing":
            raw_error = _truncate_error(str(item.get("last_error") or ""))
            escaped_error = html.escape(raw_error, quote=False)
            line = (
                f"❌ <b>{company}</b>: failed {runs} runs in a row. "
                f"Last error: {escaped_error}"
            )
        else:
            last_ok_raw = item.get("last_ok") or "never"
            last_ok = html.escape(str(last_ok_raw), quote=False)
            line = (
                f"🔇 <b>{company}</b>: 0 postings for {runs} runs in a row "
                f"(last postings seen: {last_ok})"
            )
        item_lines.append(line)

    full_message = "\n".join([HEADER_LINE, *item_lines, FOOTER_LINE])
    if len(full_message) <= max_len:
        return full_message

    for keep_count in range(len(item_lines) - 1, -1, -1):
        omitted = len(item_lines) - keep_count
        more_line = f"…and {omitted} more"
        parts = [HEADER_LINE, *item_lines[:keep_count], more_line, FOOTER_LINE]
        candidate = "\n".join(parts)
        if len(candidate) <= max_len:
            return candidate

    fallback = "\n".join([HEADER_LINE, f"…and {len(item_lines)} more", FOOTER_LINE])
    return fallback[:max_len]
