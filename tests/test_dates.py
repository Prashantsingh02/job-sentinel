"""Tests for src.dates.parse_posted."""

from __future__ import annotations

import datetime

import pytest

from src.dates import parse_posted

TODAY = datetime.date(2026, 12, 8)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        # 1. ISO date / datetime (date part as written, no TZ conversion)
        ("2026-12-01", datetime.date(2026, 12, 1)),
        ("  2026-12-01  ", datetime.date(2026, 12, 1)),
        ("2026-12-01T10:00:00Z", datetime.date(2026, 12, 1)),
        ("2026-12-01T10:00:00.123+05:30", datetime.date(2026, 12, 1)),
        ("2026-12-01 10:00", datetime.date(2026, 12, 1)),
        # 2. Month-name dates
        ("November 26, 2026", datetime.date(2026, 11, 26)),
        ("Nov 26, 2026", datetime.date(2026, 11, 26)),
        ("Nov. 26, 2026", datetime.date(2026, 11, 26)),
        ("26 November 2026", datetime.date(2026, 11, 26)),
        ("26 Nov 2026", datetime.date(2026, 11, 26)),
        ("Sept 5, 2026", datetime.date(2026, 9, 5)),
        ("sept 5, 2026", datetime.date(2026, 9, 5)),
        # 3. Workday-style relative text
        ("Posted Today", datetime.date(2026, 12, 8)),
        ("Today", datetime.date(2026, 12, 8)),
        ("Posted Yesterday", datetime.date(2026, 12, 7)),
        ("Posted 3 Days Ago", datetime.date(2026, 12, 5)),
        ("3 days ago", datetime.date(2026, 12, 5)),
        ("Posted 1 Day Ago", datetime.date(2026, 12, 7)),
        ("Posted 30+ Days Ago", datetime.date(2026, 11, 8)),
        ("Posted 0 Days Ago", datetime.date(2026, 12, 8)),
        # 4. Other relative text
        ("just now", datetime.date(2026, 12, 8)),
        ("5 hours ago", datetime.date(2026, 12, 8)),
        ("1 hour ago", datetime.date(2026, 12, 8)),
        ("45 minutes ago", datetime.date(2026, 12, 8)),
        ("2 weeks ago", datetime.date(2026, 11, 24)),
        ("a week ago", datetime.date(2026, 12, 1)),
        ("1 month ago", datetime.date(2026, 11, 8)),
        ("a month ago", datetime.date(2026, 11, 8)),
        ("3 months ago", datetime.date(2026, 9, 9)),
        # Future date clamped to today
        ("2026-12-25", TODAY),
        ("January 1, 2027", TODAY),
    ],
)
def test_parse_posted_valid_formats(raw, expected):
    """Supported date formats and relative strings parse to exact expected dates."""
    assert parse_posted(raw, TODAY) == expected


def test_parse_posted_unix_timestamps():
    """10-digit seconds and 13-digit ms Unix timestamps convert to UTC dates."""
    # Arithmetic for 2026-12-01 00:00:00 UTC:
    # 1970 to 2026 is 56 years with 14 leap years (1972..2024 every 4 yrs):
    #   56 * 365 + 14 = 20,440 + 14 = 20,454 days to 2026-01-01.
    # Days in 2026 (non-leap) from Jan 1 to Dec 1:
    #   31+28+31+30+31+30+31+31+30+31+30 = 334 days.
    # Total days = 20,454 + 334 = 20,788 days.
    # Seconds = 20,788 * 86,400 = 1,796,083,200.
    assert parse_posted("1796083200", TODAY) == datetime.date(2026, 12, 1)

    # Arithmetic for 2026-12-05 12:00:00 UTC:
    # +4 days (345,600 s) + 12 hours (43,200 s) = +388,800 s.
    # 1,796,083,200 + 388,800 = 1,796,472,000 s -> 1,796,472,000,000 ms.
    assert parse_posted("1796472000000", TODAY) == datetime.date(2026, 12, 5)


@pytest.mark.parametrize(
    "raw",
    [
        None,
        "",
        "   ",
        "2026-02-30",
        "February 30, 2026",
        "01/02/2026",
        "2/1/26",
        "garbage text",
        "123456789",        # 9 digits
        "12345678901",      # 11 digits
        "123456789012",     # 12 digits
        "12345678901234",   # 14 digits
    ],
)
def test_parse_posted_invalid_returns_none(raw):
    """Empty, impossible, ambiguous, or unrecognized inputs return None."""
    assert parse_posted(raw, TODAY) is None
