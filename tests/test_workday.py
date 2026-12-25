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
    ("ZIA Technical Support Engineer", "Pune", False),                # owner 2026-12-10
])
def test_worth_detail_fetch(title, loc, expected):
    assert W.worth_detail_fetch(title, loc) is expected


@pytest.fixture(autouse=True)
def isolated_facets_file(monkeypatch, tmp_path):
    """Never let a test write the real state/workday_facets.json."""
    monkeypatch.setattr(W, "FACETS_FILE", tmp_path / "workday_facets.json")


@pytest.fixture
def fresh_throttle(monkeypatch):
    monkeypatch.setattr(W, "_wd_last", [0.0])
    monkeypatch.setattr(W, "_wd_start", [])
    monkeypatch.setattr(W, "_wd_limited", set())
    monkeypatch.setattr(W, "_host_locks", {})
    monkeypatch.setattr(W, "_host_last", {})
    monkeypatch.setattr(W, "_host_start", {})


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


# ---- India-only slow mode (diagnosis 2026-12-08) ----
NESTED = {"facets": [{"facetParameter": "locationMainGroup", "values": [
    {"facetParameter": "locationCountry", "descriptor": "Country", "values": [
        {"descriptor": "United States of America", "id": "us", "count": 300},
        {"descriptor": "India", "id": "c4f78be1a8f14da0ab49ce1162348a5e", "count": 32}]}]}]}
FLAT = {"facets": [{"facetParameter": "CF_Country", "values": [{"descriptor": "India", "id": "in9", "count": 103}]}]}


def test_find_india_facet_uses_innermost_param():
    assert W.find_india_facet(NESTED) == {"param": "locationCountry", "ids": ["c4f78be1a8f14da0ab49ce1162348a5e"]}
    assert W.find_india_facet(FLAT) == {"param": "CF_Country", "ids": ["in9"]}
    assert W.find_india_facet({"facets": []}) is None


def test_fetch_discovers_india_filter_once_then_uses_it(fresh_throttle, monkeypatch, tmp_path):
    monkeypatch.setattr(W, "WORKDAY_GAP_S", 0)
    monkeypatch.setattr(W, "FACETS_FILE", tmp_path / "facets.json")
    bodies = []

    def fake_post(url, body, **kw):
        bodies.append(body)
        if body["appliedFacets"] == {} and body["searchText"] == "":
            return NESTED
        if body["searchText"] == "security":
            return {"total": 1, "jobPostings": [{"title": "Security Engineer", "externalPath": "/job/Pune/SE_R1",
                                                 "locationsText": "Pune, India"}]}
        return {"total": 0, "jobPostings": []}
    monkeypatch.setattr(W, "post_json", fake_post)
    monkeypatch.setattr(W, "get_json", lambda url, **k: {"jobPostingInfo": {"jobDescription": "", "location": "Pune, India"}})
    co = Company(name="X", ats="workday", slug="x", workday_host="x.wd5.myworkdayjobs.com", workday_path="E")
    jobs = list(W.fetch(co))
    assert [j.title for j in jobs] == ["Security Engineer"]
    searches = [b for b in bodies if b["searchText"]]
    assert {b["searchText"] for b in searches} == set(W.INDIA_SEARCH_TERMS)
    assert all(b["appliedFacets"] == {"locationCountry": ["c4f78be1a8f14da0ab49ce1162348a5e"]} for b in searches)
    n = len(bodies)
    list(W.fetch(co))                                   # 2nd run: no discovery request
    assert len(bodies) - n == len(W.INDIA_SEARCH_TERMS)


def test_board_without_india_filter_falls_back_and_is_cached(fresh_throttle, monkeypatch, tmp_path):
    monkeypatch.setattr(W, "WORKDAY_GAP_S", 0)
    monkeypatch.setattr(W, "FACETS_FILE", tmp_path / "facets.json")
    bodies = []
    monkeypatch.setattr(W, "post_json", lambda url, body, **k: bodies.append(body) or {"facets": [], "jobPostings": []})
    co = Company(name="Y", ats="workday", slug="y", workday_host="y.wd1.myworkdayjobs.com", workday_path="E")
    list(W.fetch(co))
    assert {b["searchText"] for b in bodies if b["searchText"]} == set(W.SEARCH_TERMS)
    import json
    assert json.loads((tmp_path / "facets.json").read_text())["y.wd1.myworkdayjobs.com/E"] == "none-v2"


CITY_ONLY = {"facets": [
    {"facetParameter": "locations", "values": [
        {"descriptor": "San Jose, California, US", "id": "us1"},
        {"descriptor": "Bangalore, India", "id": "in1"},
        {"descriptor": "IND - Pune", "id": "in2"},
        {"descriptor": "Indianapolis, Indiana", "id": "us2"},
        {"descriptor": "Hyderabad", "id": "in3"}]},
    {"facetParameter": "jobFamilyGroup", "values": [{"descriptor": "Engineering", "id": "e1"}]}]}


def test_city_level_india_filter():
    # 16 boards (Cisco, PayPal, Intel...) list places, not countries
    assert W.find_india_facet(CITY_ONLY) == {"param": "locations", "ids": ["in1", "in2", "in3"]}


def test_old_none_cache_and_old_locations_dict_are_rediscovered(fresh_throttle, monkeypatch, tmp_path):
    import json
    f = tmp_path / "facets.json"
    f.write_text(json.dumps({"a.wd1.myworkdayjobs.com/E": "none",
                             "b.wd1.myworkdayjobs.com/E": {"param": "locations", "id": "c4"},
                             "c.wd1.myworkdayjobs.com/E": {"param": "locationCountry", "id": "c9"}}))
    monkeypatch.setattr(W, "FACETS_FILE", f)
    monkeypatch.setattr(W, "WORKDAY_GAP_S", 0)
    monkeypatch.setattr(W, "post_json", lambda url, body, **k: CITY_ONLY)
    a = Company(name="A", ats="workday", slug="a", workday_host="a.wd1.myworkdayjobs.com", workday_path="E")
    b = Company(name="B", ats="workday", slug="b", workday_host="b.wd1.myworkdayjobs.com", workday_path="E")
    assert W._india_filter(a, "https://a.wd1.myworkdayjobs.com/wday/cxs/a/E/jobs", "a")["ids"] == ["in1", "in2", "in3"]
    # an old "locations" entry is discovered again (cities weren't looked for then)
    assert W._india_filter(b, "https://b.wd1.myworkdayjobs.com/wday/cxs/b/E/jobs", "b")["ids"] == ["in1", "in2", "in3"]
    assert json.loads(f.read_text())["b.wd1.myworkdayjobs.com/E"] == {"param": "locations", "ids": ["in1", "in2", "in3"]}
    # an old country entry is kept as it was, with no request
    monkeypatch.setattr(W, "post_json", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no request")))
    c = Company(name="C", ats="workday", slug="c", workday_host="c.wd1.myworkdayjobs.com", workday_path="E")
    assert W._india_filter(c, "https://c.wd1.myworkdayjobs.com/wday/cxs/c/E/jobs", "c") == {"param": "locationCountry", "ids": ["c9"]}


# Qualys-like board (2026-12-20): one "locations" list of offices. The old code saved an exact "India"
# option there (2026-12-08) that now finds 0 jobs, while the owner sees 159 jobs under "Pune" (id from
# his browser). The other names and the counts here are made up for the test.
QUALYS_LIKE = {"facets": [{"facetParameter": "locations", "values": [
    {"descriptor": "Foster City, CA", "id": "us1", "count": 40},
    {"descriptor": "India", "id": "f92a9a956d98014309d7e8f1f5cdd1cc", "count": 0},
    {"descriptor": "Pune", "id": "f92a9a956d9801a2187d97f1f5cd6ecc", "count": 159}]}]}


def test_india_office_next_to_city_offices_takes_both():
    assert W.find_india_facet(QUALYS_LIKE) == {
        "param": "locations",
        "ids": ["f92a9a956d98014309d7e8f1f5cdd1cc", "f92a9a956d9801a2187d97f1f5cd6ecc"]}


@pytest.mark.parametrize("first_look, opened_ids", [({}, ["New_R1"]), ({"Other": 1}, ["New_R1"]),
                                                    ({"X": True}, ["New_R1", "Mid_R3"])])
def test_pc_mode_skips_details_of_old_postings(fresh_throttle, monkeypatch, tmp_path, first_look, opened_ids):
    import datetime as dt
    monkeypatch.setattr(W, "FACETS_FILE", tmp_path / "facets.json")
    monkeypatch.setattr(W, "PER_HOST", True)
    monkeypatch.setattr(W, "HOST_GAP_S", 0)
    monkeypatch.setattr(W, "GLOBAL_GAP_S", 0)
    monkeypatch.setattr(W, "POSTED_SINCE", dt.date(2026, 12, 7))
    # a company's own earlier date (first look) counts for that company only
    monkeypatch.setattr(W, "POSTED_SINCE_FOR", {n: dt.date(2026, 11, 24) for n in first_look})
    monkeypatch.setattr(W, "_today", lambda: dt.date(2026, 12, 8))

    def fake_post(url, body, **kw):
        if body["searchText"] == "":
            return CITY_ONLY
        if body["searchText"] == "security":
            return {"total": 3, "jobPostings": [
                {"title": "Security Engineer", "externalPath": "/job/Pune/New_R1", "locationsText": "Pune, India", "postedOn": "Posted Today"},
                {"title": "Security Engineer", "externalPath": "/job/Pune/Old_R2", "locationsText": "Pune, India", "postedOn": "Posted 30+ Days Ago"},
                {"title": "Security Engineer", "externalPath": "/job/Pune/Mid_R3", "locationsText": "Pune, India", "postedOn": "Posted 9 Days Ago"}]}
        return {"total": 0, "jobPostings": []}
    opened = []
    monkeypatch.setattr(W, "post_json", fake_post)
    monkeypatch.setattr(W, "get_json", lambda url, **k: opened.append(url) or {"jobPostingInfo": {"location": "Pune, India"}})
    co = Company(name="X", ats="workday", slug="x", workday_host="x.wd5.myworkdayjobs.com", workday_path="E")
    jobs = list(W.fetch(co))
    assert [j.source_id.rsplit("/", 1)[1] for j in jobs] == opened_ids and len(opened) == len(opened_ids)


def test_pc_mode_company_time_limit(fresh_throttle, monkeypatch):
    monkeypatch.setattr(W, "PER_HOST", True)
    monkeypatch.setattr(W, "HOST_GAP_S", 0)
    monkeypatch.setattr(W, "GLOBAL_GAP_S", 0)
    monkeypatch.setattr(W, "COMPANY_BUDGET_S", -1)
    import pytest
    with pytest.raises(W.WorkdayBudgetExceeded):
        W._wd_call(lambda url, **k: {}, "https://slow.wd1.myworkdayjobs.com/x")


def test_pc_mode_sites_run_side_by_side_with_own_gap(fresh_throttle, monkeypatch):
    import threading
    monkeypatch.setattr(W, "PER_HOST", True)
    monkeypatch.setattr(W, "HOST_GAP_S", 0.3)
    monkeypatch.setattr(W, "GLOBAL_GAP_S", 0)
    stamps = {"a": [], "b": []}
    def go(h):
        for _ in range(2):
            W._wd_call(lambda url, **k: stamps[h].append(time.monotonic()), f"https://{h}.wd1.myworkdayjobs.com/x")
    t0 = time.monotonic()
    ts = [threading.Thread(target=go, args=(h,)) for h in "ab"]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert stamps["a"][1] - stamps["a"][0] >= 0.29          # same site: gap kept
    assert time.monotonic() - t0 < 0.55                     # two sites in parallel, not 4 x 0.3s


def test_india_filtered_results_keep_office_codes():
    # 2026-12-09: with the board's India filter on, "BLR-EGL" (no city name) was wrongly dropped
    assert W.worth_detail_fetch("Security Engineer", "BLR-EGL") is False
    assert W.worth_detail_fetch("Security Engineer", "BLR-EGL", india_filtered=True) is True
    assert W.worth_detail_fetch("Sales Engineer, Security", "BLR-EGL", india_filtered=True) is False


def test_paging_continues_when_later_pages_report_total_0(fresh_throttle, monkeypatch):
    # Workday gives the real total only on page 1; later pages may say total 0
    monkeypatch.setattr(W, "WORKDAY_GAP_S", 0)
    monkeypatch.setattr(W, "_load_facets", lambda: {"z.wd1.myworkdayjobs.com/E": "none-v2"})

    def page(offset):
        return [{"title": f"Security Engineer {offset + i}", "externalPath": f"/job/x/{offset + i}",
                 "locationsText": "Pune, India"} for i in range(W.LIMIT)]

    def fake_post(url, body, **kw):
        if body["searchText"] != "security":
            return {"total": 0, "jobPostings": []}
        o = body["offset"]
        if o >= 60:
            return {"total": 0, "jobPostings": []}
        return {"total": 60 if o == 0 else 0, "jobPostings": page(o)}
    monkeypatch.setattr(W, "post_json", fake_post)
    monkeypatch.setattr(W, "get_json", lambda url, **k: {"jobPostingInfo": {"location": "Pune, India"}})
    co = Company(name="Z", ats="workday", slug="z", workday_host="z.wd1.myworkdayjobs.com", workday_path="E")
    assert len(list(W.fetch(co))) == 60


def test_audit_classify():
    import datetime as d
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
    import audit_workday as A
    cut = d.date(2026, 12, 8)
    assert A.classify("Security Analyst", "Pune", d.date(2026, 12, 9), cut, True) == (A.KEPT, False)
    assert A.classify("Security Analyst", "Pune", d.date(2026, 12, 1), cut, True) == (A.OLD, False)
    assert A.classify("Security Analyst", "BLR-EGL", d.date(2026, 12, 9), cut, True) == (A.KEPT, True)
    assert A.classify("Security Analyst", "Austin, TX", None, cut, False) == ("location text rejected", False)
    assert A.classify("Accountant", "Pune", None, cut, True)[0] == "title not security-like"
    assert A.classify("Director, Security", "Pune", None, cut, True)[0] == "senior/sales title"


@pytest.mark.parametrize("error_type", [W.HttpError, W.RateLimited, W.WorkdayBudgetExceeded])
def test_search_failure_retains_earlier_matches_and_reports_failure(monkeypatch, error_type):
    from src import main as M
    from src.matcher import Matcher
    co = Company(name="X", ats="workday", slug="x",
                 workday_host="x.wd1.myworkdayjobs.com", workday_path="E")
    monkeypatch.setattr(W, "_india_filter", lambda *a: None)
    monkeypatch.setattr(W, "_wd_call", lambda fn, *a, **k: fn(*a, **k))
    monkeypatch.setattr(W, "_wd_limited", set())
    monkeypatch.setattr(W, "POSTED_SINCE", None)
    monkeypatch.setattr(W, "SEARCH_TERMS", ["security"])
    def search(url, body):
        if body["offset"]:
            raise error_type("search failed")
        return {"total": 21, "jobPostings": [{"title": "Security Engineer",
                "externalPath": "/job/Pune/1", "locationsText": "Pune, India"}]}
    monkeypatch.setattr(W, "post_json", search)
    monkeypatch.setattr(W, "get_json", lambda url: {"jobPostingInfo": {
        "jobDescription": "2 years of experience", "location": "Pune, India"}})
    cfg, _ = M.load_settings(None)
    name, jobs, error, count = M.scan_company(co, Matcher(cfg))
    assert error == "search failed"
    assert [j.title for j in jobs] == ["Security Engineer"]


def test_removed_detail_does_not_fail_company_or_drop_other_jobs(monkeypatch):
    from src import main as M
    from src.matcher import Matcher
    co = Company(name="X", ats="workday", slug="x",
                 workday_host="x.wd1.myworkdayjobs.com", workday_path="E")
    monkeypatch.setattr(W, "_india_filter", lambda *a: None)
    monkeypatch.setattr(W, "_wd_call", lambda fn, *a, **k: fn(*a, **k))
    monkeypatch.setattr(W, "POSTED_SINCE", None)
    monkeypatch.setattr(W, "SEARCH_TERMS", ["security"])
    monkeypatch.setattr(M.enrich, "add_detail", lambda job: False)
    monkeypatch.setattr(W, "post_json", lambda url, body: {
        "total": 3, "jobPostings": [
            {"title": f"Security Engineer {i}", "externalPath": f"/job/Pune/{i}",
             "locationsText": "Pune, India"} for i in (1, 2, 3)]})
    def detail(url):
        if url.endswith("/2"):
            raise W.HttpError("HTTP 410 Gone")
        return {"jobPostingInfo": {"jobDescription": "2 years of experience",
                                   "location": "Pune, India"}}
    monkeypatch.setattr(W, "get_json", detail)
    cfg, _ = M.load_settings(None)
    name, jobs, error, count = M.scan_company(co, Matcher(cfg))
    assert error == ""
    assert count == 3
    assert [j.source_id for j in jobs] == ["/job/Pune/1", "/job/Pune/2", "/job/Pune/3"]
    assert jobs[1].description == ""


@pytest.mark.parametrize("budget_exhausted", [False, True])
def test_search_past_200_results_or_report_incomplete(monkeypatch, budget_exhausted):
    from src import main as M
    from src.matcher import Matcher
    co = Company(name="X", ats="workday", slug="x",
                 workday_host="x.wd1.myworkdayjobs.com", workday_path="E")
    monkeypatch.setattr(W, "_india_filter", lambda *a: None)
    monkeypatch.setattr(W, "_wd_call", lambda fn, *a, **k: fn(*a, **k))
    monkeypatch.setattr(W, "POSTED_SINCE", None)
    monkeypatch.setattr(W, "SEARCH_TERMS", ["security"])
    offsets = []

    def search(url, body):
        offset = body["offset"]
        offsets.append(offset)
        if budget_exhausted and offset >= 200:
            raise W.WorkdayBudgetExceeded("test time budget exhausted")
        return {"total": 221 if offset == 0 else 0, "jobPostings": [
            {"title": f"Security Engineer {i}", "externalPath": f"/job/Pune/{i}",
             "locationsText": "Pune, India"}
            for i in range(offset, min(offset + W.LIMIT, 221))]}

    monkeypatch.setattr(W, "post_json", search)
    monkeypatch.setattr(W, "get_json", lambda url: {"jobPostingInfo": {
        "jobDescription": "2 years of experience", "location": "Pune, India"}})
    cfg, _ = M.load_settings(None)
    _, jobs, error, _ = M.scan_company(co, Matcher(cfg))
    if budget_exhausted:
        assert error == "test time budget exhausted"
        assert len(jobs) == 200
        assert offsets[-1] == 200
    else:
        assert error == ""
        assert len(jobs) == 221
        assert offsets == list(range(0, 221, W.LIMIT))
        assert jobs[-1].source_id == "/job/Pune/220"


def test_country_facet_ignores_cities_in_another_list():
    data = {"facets": [NESTED["facets"][0], CITY_ONLY["facets"][0]]}
    assert W.find_india_facet(data) == {"param": "locationCountry", "ids": ["c4f78be1a8f14da0ab49ce1162348a5e"]}
