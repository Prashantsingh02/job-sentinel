"""Tests for src.digest."""

from __future__ import annotations

import datetime
import json
from zoneinfo import ZoneInfo

import openpyxl
import pytest

from src import digest
from src.models import Job

IST = ZoneInfo("Asia/Kolkata")


class _StubJob(Job):
    """Test-only Job subclass allowing explicit fingerprint control."""

    def __init__(self, *args, custom_id: str | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self._custom_id = custom_id

    @property
    def fingerprint(self) -> str:
        if self._custom_id is not None:
            return self._custom_id
        return super().fingerprint


def _make_job(
    company: str = "Acme",
    title: str = "Security Engineer",
    url: str = "https://example.com/jobs/1",
    location: str = "Bengaluru",
    location_note: str = "india · hybrid",
    experience_note: str = "3-5 yrs",
    matched_keywords: list[str] | None = None,
    score: int = 10,
    custom_id: str | None = None,
) -> _StubJob:
    return _StubJob(
        company=company,
        title=title,
        url=url,
        location=location,
        location_note=location_note,
        experience_note=experience_note,
        matched_keywords=matched_keywords if matched_keywords is not None else ["SASE", "DLP"],
        score=score,
        custom_id=custom_id,
    )


def test_record_sent_and_load_day_round_trip(tmp_path):
    """Recording jobs and loading the same IST day returns all expected fields."""
    log_path = tmp_path / "nested" / "sent.jsonl"
    sent_at = datetime.datetime(2026, 3, 10, 14, 15, tzinfo=IST)
    jobs = [
        _make_job(company="Alpha", title="Role A", custom_id="id-1", score=20),
        _make_job(company="Beta", title="Role B", custom_id="id-2", score=15),
    ]

    written = digest.record_sent(log_path, jobs, sent_at)
    assert written == 2

    loaded = digest.load_day(log_path, datetime.date(2026, 3, 10))
    assert len(loaded) == 2
    assert [r["job_id"] for r in loaded] == ["id-1", "id-2"]
    assert loaded[0]["sent_date"] == "2026-03-10"
    assert loaded[0]["sent_time"] == "14:15"
    assert loaded[0]["company"] == "Alpha"
    assert loaded[0]["experience"] == "3-5 yrs"
    assert loaded[0]["keywords"] == "SASE, DLP"
    assert loaded[0]["score"] == 20


def test_load_day_ignores_other_days_and_deduplicates(tmp_path):
    """load_day filters by IST date and keeps only the first occurrence of each job_id."""
    log_path = tmp_path / "sent.jsonl"
    day1 = datetime.datetime(2026, 3, 10, 10, 0, tzinfo=IST)
    day1_later = datetime.datetime(2026, 3, 10, 18, 0, tzinfo=IST)
    day2 = datetime.datetime(2026, 3, 11, 10, 0, tzinfo=IST)

    digest.record_sent(
        log_path,
        [_make_job(title="First Title", custom_id="dup-1")],
        day1,
    )
    digest.record_sent(
        log_path,
        [
            _make_job(title="Duplicate Title", custom_id="dup-1"),
            _make_job(title="Unique Role", custom_id="uniq-2"),
        ],
        day1_later,
    )
    digest.record_sent(
        log_path,
        [_make_job(title="Next Day Role", custom_id="next-3")],
        day2,
    )

    loaded = digest.load_day(log_path, datetime.date(2026, 3, 10))
    assert [r["job_id"] for r in loaded] == ["dup-1", "uniq-2"]
    assert loaded[0]["title"] == "First Title"
    assert loaded[0]["sent_time"] == "10:00"


def test_naive_utc_converted_to_ist_next_day(tmp_path):
    """Naive UTC 20:00 on 2026-01-01 is stored as 2026-01-02 01:30 IST."""
    log_path = tmp_path / "sent.jsonl"
    naive_utc = datetime.datetime(2026, 1, 1, 20, 0)

    digest.record_sent(log_path, [_make_job(custom_id="utc-1")], naive_utc)

    assert digest.load_day(log_path, datetime.date(2026, 1, 1)) == []
    loaded = digest.load_day(log_path, datetime.date(2026, 1, 2))
    assert len(loaded) == 1
    assert loaded[0]["sent_date"] == "2026-01-02"
    assert loaded[0]["sent_time"] == "01:30"


def test_load_day_skips_corrupted_line_without_crashing(tmp_path, caplog):
    """Corrupted JSON lines and blank lines are skipped with a warning logged."""
    log_path = tmp_path / "sent.jsonl"
    valid_record = {
        "job_id": "ok-1",
        "sent_date": "2026-04-01",
        "sent_time": "09:00",
        "company": "Acme",
        "title": "Engineer",
        "url": "https://example.com/1",
        "location": "Remote",
        "location_note": "remote · global",
        "experience": "",
        "keywords": "python",
        "score": 5,
    }
    log_path.write_text(
        "\n" + "{not valid json\n" + json.dumps(valid_record) + "\n",
        encoding="utf-8",
    )

    with caplog.at_level("WARNING", logger="digest"):
        loaded = digest.load_day(log_path, datetime.date(2026, 4, 1))

    assert len(loaded) == 1
    assert loaded[0]["job_id"] == "ok-1"
    assert any("invalid JSON" in rec.message for rec in caplog.records)


def test_prune_log_removes_old_and_invalid_keeps_recent(tmp_path):
    """prune_log removes records older than cutoff and invalid lines, returning count."""
    log_path = tmp_path / "sent.jsonl"
    today = datetime.date(2026, 5, 1)

    digest.record_sent(
        log_path,
        [_make_job(custom_id="old-1")],
        datetime.datetime(2026, 3, 15, 12, 0, tzinfo=IST),
    )
    with log_path.open("a", encoding="utf-8") as f:
        f.write("corrupted line\n")
    digest.record_sent(
        log_path,
        [_make_job(custom_id="boundary-keep")],
        datetime.datetime(2026, 4, 1, 12, 0, tzinfo=IST),
    )
    digest.record_sent(
        log_path,
        [_make_job(custom_id="recent-keep")],
        datetime.datetime(2026, 4, 30, 12, 0, tzinfo=IST),
    )

    removed = digest.prune_log(log_path, today=today, keep_days=30)
    assert removed == 2

    remaining_lines = [
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert [r["job_id"] for r in remaining_lines] == ["boundary-keep", "recent-keep"]


@pytest.mark.parametrize(
    ("now", "expected"),
    [
        (datetime.datetime(2026, 3, 10, 22, 0, tzinfo=IST), True),
        (datetime.datetime(2026, 3, 10, 23, 29, tzinfo=IST), True),
        (datetime.datetime(2026, 3, 10, 23, 30, tzinfo=IST), False),
        (datetime.datetime(2026, 3, 10, 21, 59, tzinfo=IST), False),
        (
            datetime.datetime(2026, 3, 10, 16, 45, tzinfo=datetime.timezone.utc),
            True,
        ),
    ],
)
def test_is_end_of_day_run(now, expected):
    """is_end_of_day_run checks the IST window accurately for IST and UTC inputs."""
    assert digest.is_end_of_day_run(now) is expected


def test_build_digest_workbook_headers_sorting_hyperlink_and_formula_defense(tmp_path):
    """Workbook has exact headers, sorted rows, hyperlinks, and formula escaping."""
    out_path = tmp_path / "out" / "digest.xlsx"
    records = [
        {
            "job_id": "1",
            "sent_date": "2026-03-10",
            "sent_time": "10:00",
            "company": "Beta",
            "title": "Engineer",
            "url": "https://example.com/beta",
            "location": "Remote",
            "location_note": "remote · global",
            "experience": "2+ yrs",
            "keywords": "python",
            "score": 10,
        },
        {
            "job_id": "2",
            "sent_date": "2026-03-10",
            "sent_time": "11:00",
            "company": "Alpha",
            "title": "=CMD|' /C calc'!A0",
            "url": "https://example.com/alpha",
            "location": "Bengaluru",
            "location_note": "india · hybrid",
            "experience": "4+ yrs",
            "keywords": "SASE",
            "score": 10,
        },
        {
            "job_id": "3",
            "sent_date": "2026-03-10",
            "sent_time": "12:00",
            "company": "Zeta",
            "title": "Lead Security",
            "url": "https://example.com/zeta",
            "location": "Remote",
            "location_note": "remote · global",
            "experience": "6+ yrs",
            "keywords": "DLP",
            "score": 25,
        },
    ]

    result_path = digest.build_digest_workbook(
        records, out_path, datetime.date(2026, 3, 10)
    )
    assert result_path == out_path
    assert out_path.exists()

    wb = openpyxl.load_workbook(out_path)
    assert wb.sheetnames == ["Daily digest"]
    ws = wb["Daily digest"]

    headers = [ws.cell(row=1, column=c).value for c in range(1, 10)]
    assert headers == [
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
    assert ws.freeze_panes == "A2"
    assert ws.auto_filter.ref == "A1:I4"

    # Row 2: highest score (25, Zeta)
    assert ws.cell(row=2, column=1).value == 1
    assert ws.cell(row=2, column=2).value == "Zeta"
    assert ws.cell(row=2, column=3).value == "Lead Security"
    assert ws.cell(row=2, column=3).hyperlink.target == "https://example.com/zeta"

    # Row 3: score 10, Alpha before Beta; formula-injection title prefixed with '
    assert ws.cell(row=3, column=1).value == 2
    assert ws.cell(row=3, column=2).value == "Alpha"
    assert ws.cell(row=3, column=3).value == "'=CMD|' /C calc'!A0"
    assert ws.cell(row=3, column=3).hyperlink.target == "https://example.com/alpha"

    # Row 4: score 10, Beta
    assert ws.cell(row=4, column=1).value == 3
    assert ws.cell(row=4, column=2).value == "Beta"


def test_build_digest_workbook_empty_records(tmp_path):
    """Empty records still produce a workbook with headers and the empty-day message."""
    out_path = tmp_path / "empty.xlsx"
    day = datetime.date(2026, 3, 10)

    digest.build_digest_workbook([], out_path, day)

    wb = openpyxl.load_workbook(out_path)
    ws = wb["Daily digest"]
    assert ws.cell(row=1, column=1).value == "#"
    assert ws.cell(row=2, column=2).value == "No jobs were sent on 2026-03-10"


def test_record_sent_empty_list_writes_nothing(tmp_path):
    """Calling record_sent with an empty list writes nothing and returns 0."""
    log_path = tmp_path / "sent.jsonl"
    written = digest.record_sent(
        log_path, [], datetime.datetime(2026, 3, 10, 12, 0, tzinfo=IST)
    )
    assert written == 0
    assert not log_path.exists()
