import sys
from pathlib import Path
from urllib.parse import unquote
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.adapters import oracle as O  # noqa: E402
from src.models import Company  # noqa: E402

FACETS = {"items": [{"TotalJobsCount": 900, "requisitionList": [], "locationsFacet": [
    {"Id": 300000000228786, "Name": "India", "TotalCount": 120},
    {"Id": 300000000111111, "Name": "United States", "TotalCount": 500}]}]}


def _page(reqs, total):
    return {"items": [{"TotalJobsCount": total, "requisitionList": reqs, "locationsFacet": []}]}


def test_india_location_found():
    assert O.find_india_location(FACETS["items"][0]) == "300000000228786"
    assert O.find_india_location({"locationsFacet": [{"Id": 1, "Name": "Indiana"}]}) is None


def test_fetch_uses_india_filter_and_reads_details(monkeypatch, tmp_path):
    monkeypatch.setattr(O, "FACETS_FILE", tmp_path / "f.json")
    urls = []

    def fake(url, **kw):
        u = unquote(url)
        urls.append(u)
        if "JobRequisitionDetails" in u:
            return {"items": [{"ExternalDescriptionStr": "0-2 years of experience in SOC monitoring"}]}
        if "limit=1," in u:
            return FACETS
        if 'keyword="security"' in u and "offset=0," in u:
            return _page([{"Id": "210812676", "Title": "Security Analyst", "PostedDate": "2026-12-07T00:00:00+00:00",
                           "PrimaryLocation": "Bengaluru, Karnataka", "PrimaryLocationCountry": "IN"},
                          {"Id": "2", "Title": "Account Executive", "PrimaryLocation": "Mumbai", "PrimaryLocationCountry": "IN"}], 2)
        return _page([], 0)
    monkeypatch.setattr(O, "get_json", fake)
    co = Company(name="JPMorgan Chase", ats="oracle", slug="jpmc", oracle_host="jpmc.fa.oraclecloud.com", oracle_site="CX_1001")
    jobs = list(O.fetch(co))
    sec = jobs[0]
    assert sec.url == "https://jpmc.fa.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_1001/job/210812676"
    assert sec.location.endswith("India") and sec.posted_at == "2026-12-07" and "SOC" in sec.description
    assert all("locationId=300000000228786" in u for u in urls if "keyword=" in u)
    assert sum("JobRequisitionDetails" in u for u in urls) == 1          # sales job not opened
    assert 'Id="210812676",siteNumber=CX_1001' in [u for u in urls if "Details" in u][0]


def test_known_location_id_skips_discovery(monkeypatch, tmp_path):
    monkeypatch.setattr(O, "FACETS_FILE", tmp_path / "f.json")
    urls = []
    monkeypatch.setattr(O, "get_json", lambda url, **k: urls.append(unquote(url)) or _page([], 0))
    co = Company(name="AmEx", ats="oracle", slug="amex", oracle_host="x.fa.us2.oraclecloud.com",
                 oracle_site="CX_1", oracle_location_id="300000000228786")
    list(O.fetch(co))
    assert not any("limit=1," in u for u in urls) and "locationId=300000000228786" in urls[0]


def test_site_not_answering_is_reported(monkeypatch, tmp_path):
    import pytest
    from src.http_client import HttpError
    monkeypatch.setattr(O, "FACETS_FILE", tmp_path / "f.json")
    def boom(url, **k):
        raise HttpError("HTTP 404 (permanent)")
    monkeypatch.setattr(O, "get_json", boom)
    with pytest.raises(HttpError):
        list(O.fetch(Company(name="X", ats="oracle", slug="x", oracle_host="x.fa.oraclecloud.com", oracle_site="CX_1")))


def test_branded_host_resolved_from_careers_page(monkeypatch, tmp_path):
    monkeypatch.setattr(O, "FACETS_FILE", tmp_path / "f.json")
    pages = []
    monkeypatch.setattr(O, "get_text", lambda url, **k: pages.append(url) or
                        '<script>var host="https://ehyb.fa.us2.oraclecloud.com/hcmRestApi"</script>')
    urls = []
    monkeypatch.setattr(O, "get_json", lambda url, **k: urls.append(url) or _page([], 0))
    co = Company(name="AmEx", ats="oracle", slug="amex", oracle_host="careers.americanexpress.com",
                 oracle_site="CX_1", oracle_location_id="1")
    list(O.fetch(co)); list(O.fetch(co))
    assert all(u.startswith("https://ehyb.fa.us2.oraclecloud.com/") for u in urls)
    assert len(pages) == 1                         # looked up once, then cached


def test_branded_host_without_oracle_address_explains(monkeypatch, tmp_path):
    import pytest
    from src.http_client import HttpError
    monkeypatch.setattr(O, "FACETS_FILE", tmp_path / "f.json")
    monkeypatch.setattr(O, "get_text", lambda url, **k: "<html>nothing</html>")
    with pytest.raises(HttpError, match="does not name the Oracle address"):
        list(O.fetch(Company(name="Dell", ats="oracle", slug="d", oracle_host="jobs.dell.com", oracle_site="careers")))


def test_india_facet_with_other_name():
    item = {"locationsFacet": [{"Id": 1, "Name": "United States"}, {"Id": 7, "Name": "India (IN)"}, {"Id": 9, "Name": "Indiana"}]}
    assert O.find_india_location(item) == "7"


def test_old_none_marker_is_looked_up_again(monkeypatch, tmp_path):
    # 2026-12-09: Fortinet/Uber had "none" saved by older code; it was sent as locationId=none -> 0 jobs
    import json
    f = tmp_path / "f.json"
    f.write_text(json.dumps({"https://edel.fa.us2.oraclecloud.com/CX_2001": "none"}))
    monkeypatch.setattr(O, "FACETS_FILE", f)
    urls = []
    def fake(url, **k):
        urls.append(unquote(url))
        return FACETS if "limit=1," in unquote(url) else _page([], 0)
    monkeypatch.setattr(O, "get_json", fake)
    list(O.fetch(Company(name="Fortinet", ats="oracle", slug="edel", oracle_host="edel.fa.us2.oraclecloud.com", oracle_site="CX_2001")))
    assert not any("locationId=none" in u for u in urls)
    assert any("locationId=300000000228786" in u for u in urls)
