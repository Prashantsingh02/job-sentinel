"""Tests for src.health."""

from __future__ import annotations

import datetime
import json
from zoneinfo import ZoneInfo

from src import health

IST = ZoneInfo("Asia/Kolkata")


def test_load_state_missing_corrupt_nondict_and_defaults(tmp_path, caplog):
    """load_state handles missing, corrupt, non-dict root, and partial entries."""
    missing = tmp_path / "missing.json"
    assert health.load_state(missing) == {}

    corrupt = tmp_path / "corrupt.json"
    corrupt.write_text("{bad json", encoding="utf-8")
    with caplog.at_level("WARNING", logger="health"):
        assert health.load_state(corrupt) == {}

    non_dict = tmp_path / "list.json"
    non_dict.write_text(json.dumps(["not", "a", "dict"]), encoding="utf-8")
    with caplog.at_level("WARNING", logger="health"):
        assert health.load_state(non_dict) == {}

    partial = tmp_path / "partial.json"
    partial.write_text(
        json.dumps(
            {
                "Acme": {"consecutive_failures": 2},
                "BadEntry": "not a dict",
            }
        ),
        encoding="utf-8",
    )
    loaded = health.load_state(partial)
    assert list(loaded.keys()) == ["Acme"]
    assert loaded["Acme"] == {
        "consecutive_failures": 2,
        "consecutive_zero": 0,
        "last_count": None,
        "last_ok": None,
        "last_error": "",
        "last_alerted": None,
    }


def test_save_and_load_state_round_trip_no_temp_files(tmp_path):
    """save_state writes atomically, round-trips cleanly, and leaves no temp files."""
    state_path = tmp_path / "nested" / "health.json"
    state = {
        "Zscaler": {
            "consecutive_failures": 0,
            "consecutive_zero": 1,
            "last_count": 0,
            "last_ok": "2026-03-10 10:00",
            "last_error": "",
            "last_alerted": None,
        }
    }

    health.save_state(state_path, state)
    assert health.load_state(state_path) == state

    files_in_dir = [p.name for p in state_path.parent.iterdir()]
    assert files_in_dir == ["health.json"]


def test_record_run_error_zero_and_positive_paths():
    """record_run updates counters and fields accurately for error, zero, and positive runs."""
    state: dict = {}
    run_at = datetime.datetime(2026, 3, 10, 15, 30, tzinfo=IST)
    results = {
        "FailCo": (0, "HTTP 500"),
        "ZeroCo": (0, ""),
        "GoodCo": (12, ""),
    }
    all_companies = ["FailCo", "ZeroCo", "GoodCo"]

    returned = health.record_run(state, results, all_companies, run_at)
    assert returned is state

    assert state["FailCo"] == {
        "consecutive_failures": 1,
        "consecutive_zero": 0,
        "last_count": None,
        "last_ok": None,
        "last_error": "HTTP 500",
        "last_alerted": None,
    }
    assert state["ZeroCo"] == {
        "consecutive_failures": 0,
        "consecutive_zero": 1,
        "last_count": 0,
        "last_ok": None,
        "last_error": "",
        "last_alerted": None,
    }
    assert state["GoodCo"] == {
        "consecutive_failures": 0,
        "consecutive_zero": 0,
        "last_count": 12,
        "last_ok": "2026-03-10 15:30",
        "last_error": "",
        "last_alerted": None,
    }


def test_success_after_two_failures_resets_consecutive_failures():
    """A successful run after 2 failures resets consecutive_failures and clears last_error."""
    state: dict = {}
    companies = ["Acme"]
    t1 = datetime.datetime(2026, 3, 10, 9, 0, tzinfo=IST)
    t2 = datetime.datetime(2026, 3, 10, 15, 0, tzinfo=IST)
    t3 = datetime.datetime(2026, 3, 10, 21, 0, tzinfo=IST)

    health.record_run(state, {"Acme": (0, "timeout")}, companies, t1)
    health.record_run(state, {"Acme": (0, "timeout")}, companies, t2)
    assert state["Acme"]["consecutive_failures"] == 2

    health.record_run(state, {"Acme": (5, "")}, companies, t3)
    assert state["Acme"]["consecutive_failures"] == 0
    assert state["Acme"]["last_error"] == ""
    assert state["Acme"]["last_count"] == 5
    assert state["Acme"]["last_ok"] == "2026-03-10 21:00"


def test_removed_companies_deleted_and_missing_from_results_unchanged():
    """Companies removed from all_companies are deleted; skipped ones stay unchanged."""
    state = {
        "RemovedCo": {
            "consecutive_failures": 4,
            "consecutive_zero": 0,
            "last_count": None,
            "last_ok": None,
            "last_error": "404",
            "last_alerted": None,
        },
        "SkippedCo": {
            "consecutive_failures": 1,
            "consecutive_zero": 2,
            "last_count": 0,
            "last_ok": "2026-03-01 10:00",
            "last_error": "502",
            "last_alerted": None,
        },
    }
    run_at = datetime.datetime(2026, 3, 10, 12, 0, tzinfo=IST)

    health.record_run(
        state,
        results={"ActiveCo": (3, "")},
        all_companies=["ActiveCo", "SkippedCo", "NewSkippedCo"],
        run_at=run_at,
    )

    assert "RemovedCo" not in state
    assert state["SkippedCo"]["consecutive_failures"] == 1
    assert state["SkippedCo"]["consecutive_zero"] == 2
    assert state["SkippedCo"]["last_error"] == "502"
    assert state["NewSkippedCo"] == {
        "consecutive_failures": 0,
        "consecutive_zero": 0,
        "last_count": None,
        "last_ok": None,
        "last_error": "",
        "last_alerted": None,
    }


def test_naive_utc_run_at_converts_to_ist_next_day():
    """Naive UTC 2026-01-01 20:00 is recorded as last_ok '2026-01-02 01:30' IST."""
    state: dict = {}
    naive_utc = datetime.datetime(2026, 1, 1, 20, 0)

    health.record_run(state, {"Acme": (4, "")}, ["Acme"], naive_utc)
    assert state["Acme"]["last_ok"] == "2026-01-02 01:30"


def test_problems_thresholds_precedence_and_sort_order():
    """problems applies thresholds, prioritizes failing over empty, and sorts correctly."""
    state = {
        "beta": {
            "consecutive_failures": 3,
            "consecutive_zero": 0,
            "last_count": None,
            "last_ok": None,
            "last_error": "err-b",
            "last_alerted": None,
        },
        "Alpha": {
            "consecutive_failures": 3,
            "consecutive_zero": 10,
            "last_count": 0,
            "last_ok": "2026-02-01 09:00",
            "last_error": "err-a",
            "last_alerted": None,
        },
        "TopFail": {
            "consecutive_failures": 5,
            "consecutive_zero": 0,
            "last_count": None,
            "last_ok": None,
            "last_error": "err-top",
            "last_alerted": None,
        },
        "EmptyHigh": {
            "consecutive_failures": 0,
            "consecutive_zero": 9,
            "last_count": 0,
            "last_ok": "2026-02-10 10:00",
            "last_error": "",
            "last_alerted": None,
        },
        "EmptyLow": {
            "consecutive_failures": 2,
            "consecutive_zero": 6,
            "last_count": 0,
            "last_ok": None,
            "last_error": "transient",
            "last_alerted": None,
        },
        "Healthy": {
            "consecutive_failures": 2,
            "consecutive_zero": 5,
            "last_count": 0,
            "last_ok": None,
            "last_error": "minor",
            "last_alerted": None,
        },
    }

    found = health.problems(state, fail_threshold=3, zero_threshold=6)
    assert [(item["company"], item["kind"], item["runs"]) for item in found] == [
        ("TopFail", "failing", 5),
        ("Alpha", "failing", 3),
        ("beta", "failing", 3),
        ("EmptyHigh", "empty", 9),
        ("EmptyLow", "empty", 6),
    ]


def test_due_for_alert_and_mark_alerted():
    """Alerted companies are suppressed for the same day and allowed the next day."""
    state = {
        "Acme": {
            "consecutive_failures": 4,
            "consecutive_zero": 0,
            "last_count": None,
            "last_ok": None,
            "last_error": "timeout",
            "last_alerted": None,
        }
    }
    items = health.problems(state)
    day1 = datetime.date(2026, 3, 10)
    day2 = datetime.date(2026, 3, 11)

    due_first = health.due_for_alert(state, items, day1)
    assert len(due_first) == 1

    health.mark_alerted(state, due_first, day1)
    assert state["Acme"]["last_alerted"] == "2026-03-10"
    assert health.due_for_alert(state, items, day1) == []
    assert len(health.due_for_alert(state, items, day2)) == 1


def test_format_health_message_empty_escaping_truncation_and_max_len():
    """format_health_message handles empty input, HTML escaping, error truncation, and max_len."""
    assert health.format_health_message([]) == ""

    long_error = "E" * 250
    items = [
        {
            "company": "<script>alert(1)</script>",
            "kind": "failing",
            "runs": 4,
            "last_error": long_error,
            "last_ok": None,
        },
        {
            "company": "ZeroCorp",
            "kind": "empty",
            "runs": 7,
            "last_error": "",
            "last_ok": None,
        },
    ]

    msg = health.format_health_message(items)
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in msg
    assert "<script>" not in msg
    assert ("E" * 199 + "…") in msg
    assert ("E" * 200) not in msg
    assert "(last postings seen: never)" in msg

    many_items = [
        {
            "company": f"Company-{i}",
            "kind": "failing",
            "runs": 3,
            "last_error": "HTTP 503 Service Unavailable",
            "last_ok": None,
        }
        for i in range(200)
    ]
    truncated = health.format_health_message(many_items, max_len=500)
    assert len(truncated) <= 500
    assert "…and" in truncated
    assert truncated.startswith("⚠️ <b>Job Sentinel health check</b>")
    assert truncated.endswith(
        "Check config/companies.yaml or run scripts/validate_companies.py"
    )
