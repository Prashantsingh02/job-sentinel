import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.adapters import eightfold as E  # noqa: E402
from src.models import Company  # noqa: E402

# shape of the real careers.qualcomm.com /api/pcsx/search response (2026-12-09)
def page(ids, count):
    return {"status": 200, "error": {}, "data": {"count": count, "positions": [
        {"id": i, "name": f"Security Engineer {i}", "locations": ["Bangalore, India"],
         "standardizedLocations": ["Bengaluru, KA, IN"], "postedTs": 1796688000, "department": "IT Security",
         "workLocationOption": "onsite", "positionUrl": f"/careers/job/{i}"} for i in ids]}}

QC = Company(name="Qualcomm", ats="eightfold", slug="qualcomm", eightfold_host="careers.qualcomm.com", eightfold_domain="qualcomm.com")


def test_reads_positions_and_pages(monkeypatch):
    urls = []
    def fake(url, **k):
        urls.append(url)
        if "query=security" in url:
            start = int(url.split("start=")[1].split("&")[0])
            return page(range(start, min(start + 10, 15)), 15)
        return page([], 0)
    monkeypatch.setattr(E, "get_json", fake)
    monkeypatch.setattr(E, "GAP_S", 0)
    jobs = list(E.fetch(QC))
    assert len(jobs) == 15 and jobs[0].location == "Bangalore, India" and jobs[0].posted_at == "2026-12-08"
    assert jobs[0].url == "https://careers.qualcomm.com/careers/job/0?domain=qualcomm.com"
    assert all("location=India" in u and "domain=qualcomm.com" in u for u in urls)
    assert sum("query=security" in u for u in urls) == 2          # 10 + 5, then stops


def test_not_authorized_is_reported(monkeypatch):
    import pytest
    from src.http_client import HttpError
    monkeypatch.setattr(E, "GAP_S", 0)
    monkeypatch.setattr(E, "get_json", lambda url, **k: {"message": "Not authorized for PCSX"})
    with pytest.raises(HttpError, match="Not authorized"):
        list(E.fetch(QC))
