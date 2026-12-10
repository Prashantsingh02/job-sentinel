"""End-of-day job digest logging, pruning, scheduling, and Excel export."""

from __future__ import annotations

import datetime
import json
import logging
import os
import pathlib
import tempfile
from zoneinfo import ZoneInfo

from openpyxl import Workbook
from openpyxl.styles import Font

from .models import Job

logger = logging.getLogger("digest")

IST = ZoneInfo("Asia/Kolkata")
MAX_EXCEL_URL_LENGTH = 2079
FORMULA_PREFIXES = ("=", "+", "-", "@")

HEADERS = [
    "#",
    "Company",
    "Position",
    "Location",
    "Remote/Region",
    "Experience",
    "Keywords",
    "Sent at (IST)",
    "Link",
]

COLUMN_WIDTHS = {
    "A": 6,
    "B": 22,
    "C": 36,
    "D": 22,
    "E": 22,
    "F": 18,
    "G": 28,
    "H": 15,
    "I": 45,
}


def _to_ist(dt: datetime.datetime) -> datetime.datetime:
    """Convert a naive (assumed UTC) or timezone-aware datetime to IST."""
    if dt.tzinfo is None or dt.tzinfo.utcoffset(dt) is None:
        dt = dt.replace(tzinfo=datetime.timezone.utc)
    return dt.astimezone(IST)


def _sanitize_text(value: object) -> str:
    """Convert value to string and neutralize spreadsheet formula injection."""
    if value is None:
        return ""
    text = str(value)
    if text.startswith(FORMULA_PREFIXES):
        return f"'{text}"
    return text


def record_sent(
    log_path: str | pathlib.Path,
    jobs: list[Job],
    sent_at: datetime.datetime,
) -> int:
    """Append sent jobs as JSON Lines records in IST and return lines written."""
    if not jobs:
        return 0

    path = pathlib.Path(log_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    ist_dt = _to_ist(sent_at)
    sent_date = ist_dt.strftime("%Y-%m-%d")
    sent_time = ist_dt.strftime("%H:%M")

    lines: list[str] = []
    for job in jobs:
        record = {
            "job_id": job.fingerprint,
            "sent_date": sent_date,
            "sent_time": sent_time,
            "company": job.company,
            "title": job.title,
            "url": job.url,
            "location": job.location,
            "location_note": job.location_note,
            "experience": job.experience_note,
            "keywords": ", ".join(job.matched_keywords),
            "score": job.score,
        }
        lines.append(json.dumps(record, ensure_ascii=False) + "\n")

    with path.open("a", encoding="utf-8") as f:
        f.writelines(lines)

    return len(lines)


def load_day(log_path: str | pathlib.Path, day: datetime.date) -> list[dict]:
    """Load and de-duplicate all records for a given IST date in file order."""
    path = pathlib.Path(log_path)
    if not path.exists():
        return []

    target_date = day.isoformat()
    records: list[dict] = []
    seen_ids: set[str] = set()

    with path.open("r", encoding="utf-8") as f:
        for line_no, raw_line in enumerate(f, start=1):
            line = raw_line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                logger.warning(
                    "Skipping invalid JSON at %s:%d: %s", path, line_no, exc
                )
                continue

            if not isinstance(record, dict):
                logger.warning(
                    "Skipping non-object JSON record at %s:%d", path, line_no
                )
                continue

            if record.get("sent_date") != target_date:
                continue

            job_id = record.get("job_id")
            if job_id is not None:
                if job_id in seen_ids:
                    continue
                seen_ids.add(job_id)

            records.append(record)

    return records


def prune_log(
    log_path: str | pathlib.Path,
    today: datetime.date,
    keep_days: int = 30,
) -> int:
    """Remove records older than (today - keep_days) and invalid lines atomically."""
    path = pathlib.Path(log_path)
    if not path.exists():
        return 0

    cutoff = today - datetime.timedelta(days=keep_days)
    kept_lines: list[str] = []
    removed_count = 0

    with path.open("r", encoding="utf-8") as f:
        for line_no, raw_line in enumerate(f, start=1):
            line = raw_line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                logger.warning(
                    "Removing invalid JSON at %s:%d during prune: %s",
                    path,
                    line_no,
                    exc,
                )
                removed_count += 1
                continue

            if not isinstance(record, dict):
                logger.warning(
                    "Removing non-object JSON record at %s:%d during prune",
                    path,
                    line_no,
                )
                removed_count += 1
                continue

            sent_date_str = record.get("sent_date")
            if not isinstance(sent_date_str, str):
                removed_count += 1
                continue

            try:
                record_date = datetime.date.fromisoformat(sent_date_str)
            except ValueError:
                removed_count += 1
                continue

            if record_date < cutoff:
                removed_count += 1
            else:
                kept_lines.append(line + "\n")

    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as tmp_file:
            tmp_path = tmp_file.name
            tmp_file.writelines(kept_lines)
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise

    return removed_count


def is_end_of_day_run(
    now: datetime.datetime,
    end_hour_ist: int = 22,
    window_minutes: int = 90,
) -> bool:
    """Return True if `now` in IST falls within [end_hour_ist:00, +window_minutes)."""
    ist_now = _to_ist(now)
    window_delta = datetime.timedelta(minutes=window_minutes)

    today_start = ist_now.replace(
        hour=end_hour_ist, minute=0, second=0, microsecond=0
    )
    if today_start <= ist_now < today_start + window_delta:
        return True

    # Handle windows that cross midnight into the next day.
    yesterday_start = today_start - datetime.timedelta(days=1)
    return yesterday_start <= ist_now < yesterday_start + window_delta


def build_digest_workbook(
    records: list[dict],
    out_path: str | pathlib.Path,
    day: datetime.date,
    company_health: list[dict] | None = None,
) -> pathlib.Path:
    """Build an Excel daily digest workbook and save it atomically.
    company_health (health.report_rows) adds a "Company health" sheet of companies whose
    board found no jobs for 6+ runs, keeps failing, or never listed anything."""
    path = pathlib.Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()
    ws = wb.active
    ws.title = "Daily digest"

    ws.append(HEADERS)
    header_font = Font(bold=True)
    for col_idx in range(1, len(HEADERS) + 1):
        ws.cell(row=1, column=col_idx).font = header_font

    if not records:
        ws.cell(row=2, column=2, value=f"No jobs were sent on {day.isoformat()}")
        last_row = 2
    else:
        sorted_records = sorted(
            records,
            key=lambda r: (
                -(r.get("score") or 0),
                str(r.get("company") or "").lower(),
                str(r.get("title") or "").lower(),
            ),
        )
        for idx, rec in enumerate(sorted_records, start=1):
            row_num = idx + 1
            raw_url = str(rec.get("url") or "")

            ws.cell(row=row_num, column=1, value=idx)
            ws.cell(
                row=row_num,
                column=2,
                value=_sanitize_text(rec.get("company", "")),
            )

            pos_cell = ws.cell(
                row=row_num,
                column=3,
                value=_sanitize_text(rec.get("title", "")),
            )
            if raw_url and len(raw_url) < MAX_EXCEL_URL_LENGTH:
                pos_cell.hyperlink = raw_url
                pos_cell.style = "Hyperlink"

            ws.cell(
                row=row_num,
                column=4,
                value=_sanitize_text(rec.get("location", "")),
            )
            ws.cell(
                row=row_num,
                column=5,
                value=_sanitize_text(rec.get("location_note", "")),
            )
            ws.cell(
                row=row_num,
                column=6,
                value=_sanitize_text(rec.get("experience", "")),
            )
            ws.cell(
                row=row_num,
                column=7,
                value=_sanitize_text(rec.get("keywords", "")),
            )
            ws.cell(
                row=row_num,
                column=8,
                value=_sanitize_text(rec.get("sent_time", "")),
            )
            ws.cell(
                row=row_num,
                column=9,
                value=_sanitize_text(raw_url),
            )

        last_row = len(sorted_records) + 1

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:I{last_row}"

    for col_letter, width in COLUMN_WIDTHS.items():
        ws.column_dimensions[col_letter].width = width

    if company_health is not None:
        hs = wb.create_sheet("Company health")
        cols = ["Company", "Problem", "Runs with 0 postings", "Failed runs", "Last postings seen (IST)",
                "Last error"]
        hs.append(cols)
        for c in range(1, len(cols) + 1):
            hs.cell(row=1, column=c).font = header_font
        if not company_health:
            hs.cell(row=2, column=1, value="Every company's board listed jobs in its recent runs.")
        for r in company_health:
            hs.append([_sanitize_text(r.get("company", "")), _sanitize_text(r.get("status", "")),
                       int(r.get("zero_runs") or 0), int(r.get("failed_runs") or 0),
                       _sanitize_text(r.get("last_ok", "")), _sanitize_text(r.get("last_error", ""))])
        for letter, width in zip("ABCDEF", (30, 34, 12, 10, 20, 60)):
            hs.column_dimensions[letter].width = width
        hs.freeze_panes = "A2"

    tmp_path: str | None = None
    try:
        fd, tmp_path = tempfile.mkstemp(
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".xlsx.tmp",
        )
        os.close(fd)
        wb.save(tmp_path)
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise

    return path
