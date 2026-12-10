"""Hardened HTTP client shared by all adapters.

Production concerns handled here:
- Retries with exponential backoff + jitter on 429/5xx and connection errors.
- Per-request timeout (a hung socket must never stall the whole run).
- Respect Retry-After headers on 429.
- A realistic User-Agent (some ATS endpoints 403 the default python-requests UA).
- Small politeness delay between calls to the same host.
"""
from __future__ import annotations

import logging
import random
import threading
import time
from typing import Any, Optional
from urllib.parse import urlparse

import requests

log = logging.getLogger("http")

DEFAULT_TIMEOUT = 25          # seconds
MAX_RETRIES = 4
BACKOFF_BASE = 1.6
PER_HOST_DELAY = 0.8          # polite gap between hits to the same host

_UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36 JobSentinel/1.0"
)

_last_hit: dict[str, float] = {}
_last_hit_lock = threading.Lock()   # adapters run in a thread pool


class HttpError(Exception):
    pass


class RateLimited(HttpError):
    """The site keeps answering 429. Treated as permanent for this run."""


def _politeness_wait(url: str) -> None:
    """Reserve the next free slot for this host under a lock, then sleep outside it, so two
    threads hitting the same host are spaced PER_HOST_DELAY apart instead of firing together."""
    host = urlparse(url).netloc
    with _last_hit_lock:
        now = time.monotonic()
        slot = max(now, _last_hit.get(host, 0.0) + PER_HOST_DELAY)
        _last_hit[host] = slot
    wait = slot - now
    if wait > 0:
        time.sleep(wait)


def request_json(
    method: str,
    url: str,
    *,
    params: Optional[dict] = None,
    json_body: Optional[dict] = None,
    headers: Optional[dict] = None,
    timeout: int = DEFAULT_TIMEOUT,
    max_429_retries: int = MAX_RETRIES,
    as_text: bool = False,
) -> Any:
    """GET/POST a URL and return parsed JSON, with retries. Raises HttpError on final failure.

    max_429_retries: how many times to wait and retry after HTTP 429 before giving up
    with RateLimited. Workday passes 1: when Workday rate-limits GitHub's servers it
    keeps saying 429, and long waits only burn the run's time.
    """
    hdrs = {"User-Agent": _UA, "Accept": "text/html,application/xml;q=0.9,*/*;q=0.8" if as_text else "application/json"}
    if headers:
        hdrs.update(headers)

    last_err: Optional[Exception] = None
    n429 = 0
    for attempt in range(1, MAX_RETRIES + 1):
        _politeness_wait(url)
        try:
            resp = requests.request(
                method, url, params=params, json=json_body,
                headers=hdrs, timeout=timeout,
            )
            if resp.status_code == 429:
                n429 += 1
                if n429 > max_429_retries:
                    raise RateLimited(f"HTTP 429 rate limited (permanent for this run) for {url}")
                retry_after = resp.headers.get("Retry-After")
                # Rate limited: wait clearly longer than for other errors (5s, 10s, 20s, 40s),
                # or what the server asks for via Retry-After, capped at 60s.
                delay = float(retry_after) if (retry_after or "").isdigit() else 5.0 * (2 ** (attempt - 1))
                delay = min(delay, 60.0)
                log.warning("429 from %s — sleeping %.1fs (attempt %d)", url, delay, attempt)
                time.sleep(delay + random.uniform(0, 0.5))
                continue
            if 500 <= resp.status_code < 600:
                raise HttpError(f"HTTP {resp.status_code}")
            if 400 <= resp.status_code < 500:
                # Permanent for this run — do not retry, report upward.
                raise HttpError(f"HTTP {resp.status_code} (permanent) for {url}")
            resp.raise_for_status()
            if as_text:
                return _decode_text(resp)
            try:
                return resp.json()
            except ValueError as e:
                # A 200 that isn't JSON (bot-protection / login page) won't change on retry.
                raise HttpError(f"Response was not JSON (permanent) for {url}: {e}") from e
        except HttpError as e:
            if isinstance(e, RateLimited) or "(permanent)" in str(e):
                raise
            last_err = e
        except (requests.ConnectionError, requests.Timeout, ValueError) as e:
            last_err = e

        sleep = BACKOFF_BASE ** attempt + random.uniform(0, 0.7)
        log.warning("Retry %d/%d for %s after error: %s (sleep %.1fs)",
                    attempt, MAX_RETRIES, url, last_err, sleep)
        time.sleep(sleep)

    raise HttpError(f"Giving up on {url}: {last_err}")


def get_json(url: str, **kw: Any) -> Any:
    return request_json("GET", url, **kw)


def post_json(url: str, json_body: dict, **kw: Any) -> Any:
    return request_json("POST", url, json_body=json_body, **kw)


def _decode_text(resp: Any) -> str:
    """Decode a text response. Strips a UTF-8 byte-order mark; uses UTF-8 unless the server names a charset
    (requests otherwise assumes ISO-8859-1 and turns the BOM / non-English characters into junk)."""
    raw = resp.content or b""
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8", "replace")
    ctype = (resp.headers.get("Content-Type") or "").lower()
    enc = resp.encoding if "charset=" in ctype and resp.encoding else "utf-8"
    try:
        return raw.decode(enc, "replace")
    except LookupError:
        return raw.decode("utf-8", "replace")


def get_text(url: str, **kw: Any) -> str:
    """GET a page (HTML/XML) as text, with the same retries as get_json."""
    return request_json("GET", url, as_text=True, **kw)
