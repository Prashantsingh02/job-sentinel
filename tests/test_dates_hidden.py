"""Claude's hidden tests for TASK-003 (written to the spec)."""
import datetime
import pytest
from src.dates import parse_posted

T = datetime.date(2026, 12, 8)
D = datetime.date


@pytest.mark.parametrize("raw,exp", [
    ("POSTED 3 DAYS AGO", D(2026, 12, 5)),
    ("  posted   yesterday  ", D(2026, 12, 7)),
    ("Sept. 5, 2026", D(2026, 9, 5)),
    ("Nov 26 2026", D(2026, 11, 26)),
    ("26 Nov, 2026", D(2026, 11, 26)),
    ("an hour ago", T),
    ("Posted 2 Weeks Ago", D(2026, 11, 24)),
    ("2026-12-01T10:00:00+0530", D(2026, 12, 1)),
    ("2026-11-30T23:30:00-08:00", D(2026, 11, 30)),   # date as written, no TZ shift
    ("1796083200", D(2026, 12, 1)),
])
def test_h_valid(raw, exp):
    assert parse_posted(raw, T) == exp


@pytest.mark.parametrize("raw", [
    "September 31, 2026", "Mayo 5, 2026", "2026-13-01", "Posted 99999999 Days Ago",
    "12/08/2026", "08.12.2026", "yesterday-ish",
])
def test_h_none(raw):
    assert parse_posted(raw, T) is None


@pytest.mark.parametrize("raw", [5, 3.2, b"2026-12-01", ["x"]])
def test_h_non_string_never_raises(raw):
    assert parse_posted(raw, T) is None


def test_h_spec_iso_prefix_with_trailing_text():
    # Spec: "ISO date or datetime at the START of the string". Gemini anchored to the
    # full string and disclosed it as an uncertainty.
    assert parse_posted("2026-12-01 (updated)", T) == D(2026, 12, 1)


def test_h_never_after_today_for_relative():
    assert parse_posted("Posted 0 Days Ago", T) == T
