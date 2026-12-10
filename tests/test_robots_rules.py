"""src/robots.py: robots.txt matching that gives the same answer on Python 3.11, 3.12 and 3.13.

Review 2026-12-10: urllib.robotparser on 3.11 (owner's PC) and 3.12 (GitHub Actions) uses the
first matching line and no wildcards, so disallowed pages were opened. These cases were checked
against bare python3.11 / 3.12 / 3.13 interpreters.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from src import enrich
from src.adapters import sitemap as S
from src.models import Job
from src.robots import Rules

ROOT = Path(__file__).resolve().parent.parent

CASES = [
    # (robots.txt, url, allowed?)  — the first three were OPENED by urllib.robotparser on 3.11/3.12
    ("User-agent: *\nAllow: /\nDisallow: /jobs/\n", "https://x.test/jobs/1", False),
    ("User-agent: *\nDisallow: /*?jobId=\n", "https://x.test/JobDetail?jobId=5", False),
    ("User-agent: *\nDisallow: /*/apply$\n", "https://x.test/job/1/apply", False),
    ("User-agent: *\nAllow: /careers\nDisallow: /careers/*/JobDetail\n", "https://x.test/careers/en/JobDetail/1", False),
    ("User-agent: *\nDisallow: /*/apply$\n", "https://x.test/job/1/apply/more", True),
    ("User-agent: *\nDisallow: /jobs/\nAllow: /jobs/view/\n", "https://x.test/jobs/view/1", True),
    ("User-agent: *\nAllow: /p\nDisallow: /p\n", "https://x.test/page", True),      # tie: Allow wins
    ("User-agent: *\nDisallow:\n", "https://x.test/a", True),                       # empty = no rule
    ("User-agent: Googlebot\nDisallow: /\n", "https://x.test/a", True),             # other bot's rules
    ("User-agent: JobSentinel\nDisallow: /\n\nUser-agent: *\nAllow: /\n", "https://x.test/a", False),
    ("User-agent: a\nUser-agent: *\nDisallow: /x\n", "https://x.test/x/1", False),  # shared group
    ("User-agent: *\nDisallow: /\n", "https://x.test/robots.txt", True),
    ("<html><body>Not found</body></html>", "https://x.test/a", True),              # HTML page: no rules
    ("User-agent: *\nDisallow: /%7Ejoe/\n", "https://x.test/~joe/1", False),        # percent-encoding
    ("Disallow: /\n", "https://x.test/a", True),                                    # rule outside a group
    # review 2026-12-10, round 2: all of these must be BLOCKED
    ("User-agent: *\nSitemap: https://x.test/s.xml\nUser-agent: b\nDisallow: /x\n", "https://x.test/x", False),
    ("User-agent: *\nCrawl-delay: 1\nUser-agent: b\nDisallow: /x\n", "https://x.test/x", False),
    ("useragent: *\nDisallow: /x\n", "https://x.test/x", False),
    ("User Agent: *\nDisallow: /x\n", "https://x.test/x", False),
    ("User-agent: *\nDisallow /x\n", "https://x.test/x", False),                    # missing colon
    ("User-agent: *\nDisallow /a:b\n", "https://x.test/a:b", False),                # missing colon, ':' in value
    ("User-agent: *\nDisallow: /a:b\n", "https://x.test/a:b/c", False),             # ':' in value
    ("User-agent: JobSentinel\nDisallow: /a\n\nUser-agent: JobSentinel/1.0\nDisallow: /b\n",
     "https://x.test/b", False),                                                     # our groups combined
    ("\ufeffUser-agent: *\nDisallow: /x\n", "https://x.test/x", False),              # BOM
    ("User-agent: *\r\nDisallow: /x\r\n", "https://x.test/x/1", False),             # CRLF
    ("User-agent: *\nDisallow: /a$b\n", "https://x.test/a$b/c", False),            # '$' mid-rule = literal
    ("User-agent: *\nDisallow: /Jobs\n", "https://x.test/jobs", True),             # paths are case-sensitive
    ("User-agent: *\nDisallow: /a$\n", "https://x.test/ab", True),
    ("User-agent: *\nDisallow: /a$\n", "https://x.test/a", False),
]


@pytest.mark.parametrize("robots, url, ok", CASES)
def test_rules(robots, url, ok):
    assert Rules(robots).can_fetch("*", url) is ok


def test_crawl_delay():
    assert Rules("User-agent: *\nCrawl-delay: 7\n").crawl_delay("*") == 7.0
    assert Rules("User-agent: *\nDisallow: /x\n").crawl_delay("*") is None


@pytest.mark.parametrize("exe", ["python3.11", "python3.12", "python3.13"])
def test_same_answers_on_every_installed_python(exe):
    """Runs the same cases with each Python found on this machine (skips the missing ones)."""
    path = shutil.which(exe)
    if not path:
        pytest.skip(f"{exe} not installed here")
    script = (
        "import json, sys; sys.path.insert(0, sys.argv[1]); from src.robots import Rules; "
        "cases = json.loads(sys.stdin.read()); "
        "print(json.dumps([Rules(r).can_fetch('*', u) for r, u, _ in cases]))"
    )
    out = subprocess.run([path, "-I", "-c", script, str(ROOT)], input=json.dumps(CASES),
                         capture_output=True, text=True, timeout=60, check=True).stdout
    assert json.loads(out) == [ok for _, _, ok in CASES]


# ---- the job-page reader (src/enrich.py) uses these rules ------------------------------------

def _fake(monkeypatch, robots=None, exc=None):
    calls = []

    def get_text(url, **kw):
        calls.append(url)
        if url.endswith("/robots.txt"):
            if exc:
                raise exc
            return robots
        return "<html><div>Requirements: 1-3 years of experience</div></html>"
    monkeypatch.setattr(enrich, "get_text", get_text)
    return calls


def _job(url):
    return Job(company="Acme", title="Security Engineer", url=url, description="Short teaser.")


@pytest.mark.parametrize("robots, url", [(r, u) for r, u, ok in CASES[:4]])
def test_job_page_disallowed_by_wildcard_or_longest_rule_is_not_opened(monkeypatch, robots, url):
    calls = _fake(monkeypatch, robots=robots)
    assert not enrich.add_detail(_job(url))
    assert url not in calls


def test_long_crawl_delay_means_page_not_opened(monkeypatch):
    calls = _fake(monkeypatch, robots=f"User-agent: *\nCrawl-delay: {enrich.MAX_CRAWL_DELAY + 1:g}\n")
    assert not enrich.add_detail(_job("https://slow.test/jobs/1"))
    assert calls == ["https://slow.test/robots.txt"]


def test_short_crawl_delay_still_opens(monkeypatch):
    monkeypatch.setattr(enrich.time, "sleep", lambda s: None)
    _fake(monkeypatch, robots=f"User-agent: *\nCrawl-delay: {enrich.MAX_CRAWL_DELAY:g}\n")
    assert enrich.add_detail(_job("https://ok.test/jobs/1"))


def test_unexpected_robots_error_does_not_crash_the_scan(monkeypatch):
    # e.g. requests.TooManyRedirects is not an HttpError: it must not escape add_detail (that
    # failed the whole company's scan). Owner decision 2026-12-10: then there are no rules.
    calls = _fake(monkeypatch, exc=RuntimeError("Exceeded 30 redirects."))
    assert enrich.add_detail(_job("https://loop.test/jobs/1"))
    assert calls == ["https://loop.test/robots.txt", "https://loop.test/jobs/1"]


def test_unexpected_page_error_does_not_crash_the_scan(monkeypatch):
    def get_text(url, **kw):
        if url.endswith("/robots.txt"):
            return ""
        raise RuntimeError("Connection broken: IncompleteRead")
    monkeypatch.setattr(enrich, "get_text", get_text)
    assert not enrich.add_detail(_job("https://broken.test/jobs/1"))


# ---- the sitemap reader uses the same rules ---------------------------------------------------

def test_sitemap_reader_respects_wildcard_rule(monkeypatch):
    monkeypatch.setattr(S, "_robots", {})
    monkeypatch.setattr(S, "DEFAULT_DELAY", 0)
    calls = []

    def get_text(url, **kw):
        calls.append(url)
        return "User-agent: *\nAllow: /\nDisallow: /*?jobId=\n" if url.endswith("/robots.txt") else "<html/>"
    monkeypatch.setattr(S, "get_text", get_text)
    assert S._polite_get("https://careers.acme.test/JobDetail?jobId=5") is None
    assert "https://careers.acme.test/JobDetail?jobId=5" not in calls


def test_hostile_wildcard_rule_cannot_hang_the_check():
    # Review 2026-12-10: a regex-based matcher took > 5 minutes on this; the step-by-step one is instant.
    import time
    rules = Rules("User-agent: *\nDisallow: /*a*a*a*a*a*a*a*a*a*a*b\n")
    t = time.monotonic()
    assert rules.can_fetch("*", "https://x.test/" + "a" * 2000)
    assert time.monotonic() - t < 2


def test_sitemap_skips_page_when_crawl_delay_is_huge(monkeypatch):
    monkeypatch.setattr(S, "_robots", {})
    monkeypatch.setattr(S, "DEFAULT_DELAY", 0)
    slept = []
    monkeypatch.setattr(S.time, "sleep", lambda x: slept.append(x))
    for delay in ("inf", "1e9", "31"):
        S._robots.clear()
        monkeypatch.setattr(S, "get_text", lambda url, d=delay, **kw:
                            f"User-agent: *\nCrawl-delay: {d}\n" if url.endswith("/robots.txt") else "<html/>")
        assert S._polite_get("https://slow.test/jobs/1") is None
    assert slept == []
