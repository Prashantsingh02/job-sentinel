import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.adapters import jibe as J  # noqa: E402
from src.models import Company  # noqa: E402

AMD = Company(name="AMD", ats="jibe", slug="amd", jibe_host="careers.amd.com", jibe_job_path="/careers-home/jobs/")

def feed(ids, total):   # shape of the real careers.amd.com /api/jobs response (2026-12-09)
    return {"totalCount": total, "count": total, "jobs": [{"data": {
        "req_id": str(i), "title": "Security Engineer, Product Security", "full_location": "Bangalore, India",
        "country": "India", "posted_date": "2026-11-26T04:54:00+0000",
        "description": "<p>1-3 years of experience in <b>SOC</b></p>", "qualifications": "", "location_type": ""}} for i in ids]}


def test_reads_feed_and_pages(monkeypatch):
    urls = []
    def fake(url, **k):
        urls.append(url)
        if "keywords=security" in url:
            p = int(url.split("page=")[1])
            return feed(range((p - 1) * 10, min(p * 10, 13)), 13)
        return feed([], 0)
    monkeypatch.setattr(J, "get_json", fake)
    jobs = list(J.fetch(AMD))
    assert len(jobs) == 13 and jobs[0].url == "https://careers.amd.com/careers-home/jobs/0"
    assert jobs[0].posted_at == "2026-11-26" and "1-3 years of experience in SOC" in jobs[0].description
    assert all("location=India" in u for u in urls) and sum("keywords=security" in u for u in urls) == 2


def test_not_a_jibe_site(monkeypatch):
    import pytest
    from src.http_client import HttpError
    monkeypatch.setattr(J, "get_json", lambda url, **k: {"error": "nope"})
    with pytest.raises(HttpError, match="not a Jibe job feed"):
        list(J.fetch(AMD))


def test_unverified_sites_use_the_feeds_apply_link(monkeypatch):
    f = feed([7], 1)
    f["jobs"][0]["data"]["apply_url"] = "https://careers-se.icims.com/jobs/7/login"
    monkeypatch.setattr(J, "get_json", lambda url, **k: f if "keywords=security" in url else feed([], 0))
    se = Company(name="Schneider Electric", ats="jibe", slug="se", jibe_host="careers.se.com")
    assert [j.url for j in J.fetch(se)] == ["https://careers-se.icims.com/jobs/7/login"]
