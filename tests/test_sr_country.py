import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.adapters import smartrecruiters as SR  # noqa: E402
from src.models import Company  # noqa: E402


def test_country_filter_sent_only_when_set(monkeypatch):
    seen = []
    monkeypatch.setattr(SR, "get_json", lambda url, params=None, **k: seen.append(params) or {"content": []})
    list(SR.fetch(Company(name="Bosch", ats="smartrecruiters", slug="BoschGroup", country="in")))
    list(SR.fetch(Company(name="X", ats="smartrecruiters", slug="x")))
    assert seen[0]["country"] == "in" and "country" not in seen[1]


def _sr_jobs(monkeypatch, location):
    from src.adapters import smartrecruiters
    posting = {"id": "1", "name": "Vulnerability and Compliance Engineer", "location": location}
    monkeypatch.setattr(smartrecruiters, "get_json",
                        lambda url, params=None, **k: {"content": [posting], "totalFound": 1} if params else posting)
    return list(smartrecruiters.fetch(Company("Wabtec", "smartrecruiters", "wabtec", country="in")))


def test_india_country_code_counts_as_india_whatever_the_city(monkeypatch):
    from src.matcher import location_ok
    job, = _sr_jobs(monkeypatch, {"city": "Indi", "region": "KA", "country": "in"})      # real Wabtec posting, 2026-12-25
    assert job.location == "Indi, KA, India" and location_ok(job) == (True, "india")


def test_indiana_region_code_is_not_india(monkeypatch):
    from src.matcher import location_ok
    job, = _sr_jobs(monkeypatch, {"city": "Carmel", "region": "IN", "country": "us"})
    assert job.location == "Carmel, IN, us" and not location_ok(job)[0]
