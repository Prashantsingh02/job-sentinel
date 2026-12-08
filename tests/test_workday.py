"""Workday adapter: throttle, time budget, and which jobs get a (costly) detail call."""
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.adapters import workday as W  # noqa: E402
from src.models import Company  # noqa: E402


@pytest.mark.parametrize("title,loc,expected", [
    ("Security Engineer", "Bengaluru, India", True),
    ("SOC Analyst", "Remote - India", True),
    ("Security Engineer", "3 Locations", True),
    ("Security Engineer", "", True),
    ("Security Engineer", "USA - Remote", False),             # region-locked remote
    ("Security Engineer", "Austin, TX", False),               # onsite abroad
    ("Specialist Sales Manager, ASPM Cloud", "Japan - Tokyo", False),   # REAL from the log
    ("Senior Sales Engineer - Data Security", "Washington", False),     # REAL from the log
    ("Kubernetes Platform Architect", "IND-Bangalore", False),          # not security
    ("ZIA Support Engineer", "Pune", True),
])
def test_worth_detail_fetch(title, loc, expected):
    assert W.worth_detail_fetch(title, loc) is expected


@pytest.fixture
def fresh_throttle(monkeypatch):
    monkeypatch.setattr(W, "_wd_last", [0.0])
    monkeypatch.setattr(W, "_wd_start", [])
    monkeypatch.setattr(W, "_wd_limited", set())


def test_throttle_spaces_calls(fresh_throttle, monkeypatch):
    monkeypatch.setattr(W, "WORKDAY_GAP_S", 0.2)
    stamps = []
    for _ in range(3):
        W._wd_call(lambda **k: stamps.append(time.monotonic()))
    assert stamps[1] - stamps[0] >= 0.19 and stamps[2] - stamps[1] >= 0.19


def test_budget_stops_further_calls(fresh_throttle, monkeypatch):
    monkeypatch.setattr(W, "WORKDAY_GAP_S", 0)
    monkeypatch.setattr(W, "WORKDAY_BUDGET_S", 0.05)
    W._wd_call(lambda **k: None)
    time.sleep(0.1)
    with pytest.raises(W.WorkdayBudgetExceeded):
        W._wd_call(lambda **k: None)


def test_fetch_only_details_relevant_jobs(fresh_throttle, monkeypatch):
    monkeypatch.setattr(W, "WORKDAY_GAP_S", 0)
    page = {"total": 3, "jobPostings": [
        {"title": "Security Engineer", "externalPath": "/job/Pune/Security-Engineer_R1", "locationsText": "Pune, India",
         "postedOn": "Posted 2 Days Ago"},
        {"title": "Sales Specialist, Security", "externalPath": "/job/Texas/Sales_R2", "locationsText": "Texas"},
        {"title": "Security Engineer", "externalPath": "/job/US/SE_R3", "locationsText": "USA - Remote"},
    ]}
    details = []
    monkeypatch.setattr(W, "post_json", lambda url, body, **k: page if body["offset"] == 0 else {"jobPostings": []})

    def fake_get(url, **k):
        details.append(url)
        return {"jobPostingInfo": {"jobDescription": "2 years of experience", "location": "Pune, India"}}
    monkeypatch.setattr(W, "get_json", fake_get)
    jobs = list(W.fetch(Company(name="X", ats="workday", slug="x",
                                workday_host="x.wd1.myworkdayjobs.com", workday_path="Ext")))
    assert [j.source_id for j in jobs] == ["/job/Pune/Security-Engineer_R1"]
    assert len(details) == 1          # no detail calls for the sales job or the US-only job


# ---- fail-fast + circuit breaker (validate run 2026-12-08 took 27 min on 429 back-offs) ----
def test_http_client_gives_up_after_max_429_retries(monkeypatch):
    from src import http_client as H

    class R:
        status_code = 429
        headers = {}
    calls = []
    monkeypatch.setattr(H.requests, "request", lambda *a, **k: calls.append(1) or R())
    monkeypatch.setattr(H.time, "sleep", lambda s: None)
    with pytest.raises(H.RateLimited):
        H.get_json("https://x.wd1.myworkdayjobs.com/a", max_429_retries=1)
    assert len(calls) == 2          # first try + one retry, then give up


def test_rate_limited_company_fails_and_breaker_trips(fresh_throttle, monkeypatch):
    from src.http_client import RateLimited
    monkeypatch.setattr(W, "WORKDAY_GAP_S", 0)
    monkeypatch.setattr(W, "_wd_limited", set())
    posts = []

    def fake_post(url, body, **kw):
        posts.append(url)
        assert kw.get("max_429_retries") == W.WORKDAY_429_RETRIES
        raise RateLimited("HTTP 429")
    monkeypatch.setattr(W, "post_json", fake_post)
    for i in range(3):
        with pytest.raises(RateLimited):
            list(W.fetch(Company(name=f"C{i}", ats="workday", slug="c",
                                 workday_host=f"c{i}.wd1.myworkdayjobs.com", workday_path="E")))
    n = len(posts)
    with pytest.raises(RateLimited):   # breaker open: no request is even sent
        list(W.fetch(Company(name="C9", ats="workday", slug="c", workday_host="c9.wd1.myworkdayjobs.com",
                             workday_path="E")))
    assert len(posts) == n == 3


def test_rotation_each_workday_company_once_a_day():
    from datetime import datetime, timezone
    from src import main as M
    cos = [Company(name=f"W{i}", ats="workday", slug="w", workday_host="w.wd1.myworkdayjobs.com",
                   workday_path="E") for i in range(20)] + [Company(name="G", ats="greenhouse", slug="g")]
    runs = [datetime(2026, 12, 9, h, 30, tzinfo=timezone.utc) for h in (4, 8, 12, 16)]   # the 4 cron times
    seen = []
    for t in runs:
        picked = M.workday_rotation(cos, t)
        assert any(c.name == "G" for c in picked)                    # non-Workday: every run
        seen += [c.name for c in picked if c.ats == "workday"]
    assert sorted(seen) == sorted(f"W{i}" for i in range(20))       # each Workday company exactly once
    assert len(M.workday_rotation(cos, runs[0], scan_all=True)) == 21
