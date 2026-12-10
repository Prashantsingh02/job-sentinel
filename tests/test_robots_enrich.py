"""robots.txt is respected before the bot opens a job's own page (src/enrich.py, 2026-12-10).

Owner rule (HANDOFF §7.4): respect robots.txt. Rajat's job-page reader (2026-12-09) opened pages
without checking it.
"""
import json

import pytest

from src import enrich
from src import main as MAIN
from src.models import Job
from tests.test_main_flow import J as FlowJob, env  # noqa: F401 — end-to-end fixture

PAGE = ('<html><script type="application/ld+json">'
        + json.dumps({"@type": "JobPosting", "description": "Requirements: 1-3 years of experience in a SOC.",
                      "datePosted": "2026-12-01"})
        + "</script></html>")


def _job(url="https://careers.acme.test/jobs/42"):
    return Job(company="Acme", title="Security Engineer", url=url, description="Short teaser.")


def _site(monkeypatch, robots=None, robots_error=None):
    """Fake network: robots.txt answer (text, or an HttpError message), job pages return PAGE."""
    calls = []

    def fake_get_text(url, **kw):
        calls.append(url)
        if url.endswith("/robots.txt"):
            if robots_error:
                raise enrich.HttpError(robots_error)
            return robots
        return PAGE
    monkeypatch.setattr(enrich, "get_text", fake_get_text)
    return calls


def test_disallowed_page_is_not_opened(monkeypatch):
    calls = _site(monkeypatch, robots="User-agent: *\nDisallow: /jobs/\n")
    j = _job()
    assert not enrich.add_detail(j)
    assert calls == ["https://careers.acme.test/robots.txt"]       # job page never requested
    assert j.description == "Short teaser."


def test_allowed_page_is_opened(monkeypatch):
    calls = _site(monkeypatch, robots="User-agent: *\nDisallow: /admin/\n")
    j = _job()
    assert enrich.add_detail(j)
    assert calls[-1] == j.url and "1-3 years" in j.description


def test_rule_for_another_bot_does_not_block_us(monkeypatch):
    _site(monkeypatch, robots="User-agent: Googlebot\nDisallow: /\n")
    assert enrich.add_detail(_job())


@pytest.mark.parametrize("err", ["HTTP 404 (permanent) for https://careers.acme.test/robots.txt",
                                 "HTTP 403 (permanent) for https://careers.acme.test/robots.txt"])
def test_missing_robots_txt_means_no_rules(monkeypatch, err):
    # RFC 9309: a 4xx answer for robots.txt means there are no restrictions.
    _site(monkeypatch, robots_error=err)
    assert enrich.add_detail(_job())


@pytest.mark.parametrize("err", ["Giving up on https://careers.acme.test/robots.txt: HTTP 503",
                                 "HTTP 429 rate limited (permanent for this run) for https://careers.acme.test/robots.txt",
                                 "Giving up on https://careers.acme.test/robots.txt: Connection refused"])
def test_unreachable_robots_txt_means_no_rules(monkeypatch, err):
    # Owner decision 2026-12-10: robots.txt can't be reached -> open the page anyway.
    # (RFC 9309 says "assume disallow"; the owner chose otherwise.)
    calls = _site(monkeypatch, robots_error=err)
    assert enrich.add_detail(_job())
    assert calls[-1] == _job().url


def test_robots_txt_read_once_per_site(monkeypatch):
    calls = _site(monkeypatch, robots="User-agent: *\nAllow: /\n")
    for n in range(3):
        enrich.add_detail(_job(f"https://careers.acme.test/jobs/{n}"))
    assert calls.count("https://careers.acme.test/robots.txt") == 1


def test_crawl_delay_is_waited_out(monkeypatch):
    _site(monkeypatch, robots="User-agent: *\nCrawl-delay: 5\n")
    slept = []
    monkeypatch.setattr(enrich.time, "sleep", lambda s: slept.append(s))
    enrich.add_detail(_job("https://careers.acme.test/jobs/1"))
    enrich.add_detail(_job("https://careers.acme.test/jobs/2"))
    assert slept and max(slept) > 4                                # second page waited ~5 s


def test_job_with_blocked_page_is_still_sent(env, monkeypatch):
    """A page we may not open loses nothing: the job is judged on the board's own text."""
    feed, sent, run = env
    _site(monkeypatch, robots="User-agent: *\nDisallow: /\n")
    feed["jobs"] = [FlowJob(1, title="Security Engineer")]
    feed["jobs"][0].description = "Apply now."
    run()
    assert sent == [["Security Engineer"]]
    rec = json.loads(MAIN.SENT_LOG.read_text("utf-8").splitlines()[0])
    assert rec["experience"].startswith("unspecified")
