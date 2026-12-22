"""Parse raw job posting date strings into UTC dates."""

from __future__ import annotations

import datetime
import logging
import re

logger = logging.getLogger("dates")

_MONTHS: dict[str, int] = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}

# 1. ISO date or datetime at the start of the string.
# Claude 2026-12-08: spec says "at the START of the string", so any trailing text is
# allowed ("2026-12-01 (updated)"). Gemini's original required the whole string to be
# an ISO date/datetime; it disclosed this as an uncertainty. (?!\d) stops "2026-12-011".
_ISO_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})(?!\d)")

# 2. Month-name dates: "November 26, 2026", "Nov. 26, 2026", "Sept 5, 2026"
_MDY_RE = re.compile(
    r"^([a-z]+)\.?\s+(\d{1,2}),?\s+(\d{4})$",
    re.IGNORECASE,
)

# 2b. Day-first month-name dates: "26 November 2026", "26 Nov 2026"
_DMY_RE = re.compile(
    r"^(\d{1,2})\s+([a-z]+)\.?,?\s+(\d{4})$",
    re.IGNORECASE,
)

# 3 & 4. Relative text (optional leading "posted ")
_REL_TODAY_RE = re.compile(
    r"^(?:posted\s+)?(?:today|just\s+now)$",
    re.IGNORECASE,
)
_REL_YESTERDAY_RE = re.compile(
    r"^(?:posted\s+)?yesterday$",
    re.IGNORECASE,
)
_REL_SUBDAY_RE = re.compile(
    r"^(?:posted\s+)?(?:a|an|\d+)\s+(?:minute|minutes|min|mins|hour|hours|hr|hrs)\s+ago$",
    re.IGNORECASE,
)
_REL_DAYS_RE = re.compile(
    r"^(?:posted\s+)?(\d+)\+?\s+days?\s+ago$",
    re.IGNORECASE,
)
_REL_WEEKS_RE = re.compile(
    r"^(?:posted\s+)?(a|an|\d+)\+?\s+weeks?\s+ago$",
    re.IGNORECASE,
)
_REL_MONTHS_RE = re.compile(
    r"^(?:posted\s+)?(a|an|\d+)\+?\s+months?\s+ago$",
    re.IGNORECASE,
)

# 5. Unix timestamps: 10 digits (seconds) or 13 digits (milliseconds)
_UNIX_RE = re.compile(r"^(\d{10}|\d{13})$")


def _clamp(parsed: datetime.date, today: datetime.date) -> datetime.date:
    """Ensure the returned date is never in the future relative to today."""
    return today if parsed > today else parsed


def _parse_quantity(token: str) -> int:
    """Convert 'a'/'an' or a digit string into an integer count."""
    if token.lower() in ("a", "an"):
        return 1
    return int(token)


def parse_posted(raw: str | None, today: datetime.date) -> datetime.date | None:
    """Parse a raw job posting date string into a date, or None if unparseable."""
    if not isinstance(raw, str):
        logger.debug("Unparseable posted_at (non-string): %r", raw)
        return None

    text = raw.strip()
    if not text:
        logger.debug("Unparseable posted_at (empty): %r", raw)
        return None

    try:
        # 1. ISO date / datetime prefix (no timezone conversion)
        iso_match = _ISO_RE.match(text)
        if iso_match:
            year, month, day = map(int, iso_match.groups())
            return _clamp(datetime.date(year, month, day), today)

        # 2. Month-name dates (Month Day, Year)
        mdy_match = _MDY_RE.match(text)
        if mdy_match:
            month_str, day_str, year_str = mdy_match.groups()
            month_num = _MONTHS.get(month_str.lower())
            if month_num is not None:
                return _clamp(
                    datetime.date(int(year_str), month_num, int(day_str)),
                    today,
                )

        # 2b. Month-name dates (Day Month Year)
        dmy_match = _DMY_RE.match(text)
        if dmy_match:
            day_str, month_str, year_str = dmy_match.groups()
            month_num = _MONTHS.get(month_str.lower())
            if month_num is not None:
                return _clamp(
                    datetime.date(int(year_str), month_num, int(day_str)),
                    today,
                )

        # 3 & 4. Relative text
        if _REL_TODAY_RE.match(text) or _REL_SUBDAY_RE.match(text):
            return today

        if _REL_YESTERDAY_RE.match(text):
            return today - datetime.timedelta(days=1)

        days_match = _REL_DAYS_RE.match(text)
        if days_match:
            days = int(days_match.group(1))
            return today - datetime.timedelta(days=days)

        weeks_match = _REL_WEEKS_RE.match(text)
        if weeks_match:
            weeks = _parse_quantity(weeks_match.group(1))
            return today - datetime.timedelta(days=weeks * 7)

        months_match = _REL_MONTHS_RE.match(text)
        if months_match:
            months = _parse_quantity(months_match.group(1))
            return today - datetime.timedelta(days=months * 30)

        # 5. Unix timestamps (10-digit seconds or 13-digit milliseconds -> UTC date)
        unix_match = _UNIX_RE.match(text)
        if unix_match:
            digits = unix_match.group(1)
            seconds = int(digits) / 1000 if len(digits) == 13 else int(digits)
            dt = datetime.datetime.fromtimestamp(seconds, tz=datetime.timezone.utc)
            return _clamp(dt.date(), today)
    except (ValueError, OverflowError, OSError) as exc:
        logger.debug("Failed to parse posted_at %r: %s", raw, exc)
        return None

    logger.debug("Unrecognized posted_at format: %r", raw)
    return None


def absolute_posted(raw: str | None) -> datetime.date | None:
    """The posting date only when the site gives a real calendar date (ISO, "Nov 26, 2026",
    "26 Nov 2026", Unix time). Relative text ("Posted 3 Days Ago", "30+ Days Ago") gives None:
    it is turned into a date by counting back from today, so "30+ Days Ago" would look like a
    new date every day. Used to re-alert a seen job whose posting date changed (owner, 2026-12-22).
    """
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    if not (_ISO_RE.match(text) or _MDY_RE.match(text) or _DMY_RE.match(text) or _UNIX_RE.match(text)):
        return None
    far = datetime.date(9999, 12, 31)   # no clamping to "today": the raw date is compared as given
    return parse_posted(text, far)


def relative_posted(raw: str | None, today: datetime.date) -> datetime.date | None:
    """A day-exact relative date ("Posted Today", "Posted Yesterday", "Posted 3 Days Ago", "5 hours
    ago") as a date. None for anything vaguer ("30+ Days Ago", weeks, months) or for real calendar
    dates (absolute_posted handles those). Used for the Workday repost rule (owner, 2026-12-22)."""
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    if _REL_TODAY_RE.match(text) or _REL_SUBDAY_RE.match(text) or _REL_YESTERDAY_RE.match(text):
        return parse_posted(text, today)
    m = _REL_DAYS_RE.match(text)
    if m and "+" not in text:
        return parse_posted(text, today)
    return None

