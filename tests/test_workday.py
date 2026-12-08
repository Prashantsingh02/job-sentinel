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


def test_throttle_spaces_calls(fresh_throttle, monkeypatch):
    monkeypatch.setattr(W, "WORKDAY_GAP_S", 0.2)
    stamps = []
    for _ in range(3):
        W._wd_call(lambda: stamps.append(time.monotonic()))
    assert stamps[1] - stamps[0] >= 0.19 and stamps[2] - stamps[1] >= 0.19


def test_budget_stops_further_calls(fresh_throttle, monkeypatch):
    monkeypatch.setattr(W, "WORKDAY_GAP_S", 0)
    monkeypatch.setattr(W, "WORKDAY_BUDGET_S", 0.05)
    W._wd_call(lambda: None)
    time.sleep(0.1)
    with pytest.raises(W.WorkdayBudgetExceeded):
        W._wd_call(lambda: None)


def test_fetch_only_details_relevant_jobs(fresh_throttle, monkeypatch):
    monkeypatch.setattr(W, "WORKDAY_GAP_S", 0)
    page = {"total": 3, "jobPostings": [
        {"title": "Security Engineer", "externalPath": "/job/Pune/Security-Engineer_R1", "locationsText": "Pune, India",
         "postedOn": "Posted 2 Days Ago"},
        {"title": "Sales Specialist, Security", "externalPath": "/job/Texas/Sales_R2", "locationsText": "Texas"},
        {"title": "Security Engineer", "externalPath": "/job/US/SE_R3", "locationsText": "USA - Remote"},
    ]}
    details = []
    monkeypatch.setattr(W, "post_json", lambda url, body: page if body["offset"] == 0 else {"jobPostings": []})

    def fake_get(url):
        details.append(url)
        return {"jobPostingInfo": {"jobDescription": "2 years of experience", "location": "Pune, India"}}
    monkeypatch.setattr(W, "get_json", fake_get)
    jobs = list(W.fetch(Company(name="X", ats="workday", slug="x",
                                workday_host="x.wd1.myworkdayjobs.com", workday_path="Ext")))
    assert [j.source_id for j in jobs] == ["/job/Pune/Security-Engineer_R1"]
    assert len(details) == 1          # no detail calls for the sales job or the US-only job
