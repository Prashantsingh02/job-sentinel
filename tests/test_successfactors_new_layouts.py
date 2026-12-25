"""SuccessFactors newer layouts (2026-12-23): JSON search (SAP, BT, Danfoss, Worldline), job tiles
(Air India, Schaeffler, Tata AutoComp), table rows with attributes before class (Axis Max Life).
Shapes from the owner's Chrome check, described in chat (no raw pages saved yet). No network."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.adapters import successfactors as SF  # noqa: E402
from src.http_client import HttpError  # noqa: E402
from src.matcher import MatchConfig, Matcher  # noqa: E402
from src.models import Company  # noqa: E402

BT = Company(name="BT Group", ats="successfactors", slug="bt", sf_url="https://jobs.bt.com", sf_json_locale="en_GB")


def resp(i, title="Security Analyst", locs=("Bangalore, IN",), brand="BTGroup", start="05/12/2026"):
    return {"response": {"id": str(1000 + i), "unifiedStandardTitle": title, "unifiedUrlTitle": title.replace(" ", "-"),
                         "unifiedStandardStart": start, "jobLocationShort": list(locs), "brandUrl": brand}}


def test_json_body_paging_link_and_dates(monkeypatch):
    import src.http_client as H
    calls = []

    def fake(url, body, **kw):
        calls.append((url, body))
        p = body["pageNumber"]
        if body["keywords"] != "security":
            return {"jobSearchResult": [], "totalJobs": 0}
        return {"jobSearchResult": [resp(i) for i in range(p * 10, min(p * 10 + 10, 15))], "totalJobs": 15}
    monkeypatch.setattr(H, "post_json", fake)
    got = list(SF.fetch(BT))
    assert len(got) == 15
    url, b = calls[0]
    assert url == "https://jobs.bt.com/services/recruiting/v1/jobs"
    assert b["locale"] == "en_GB" and b["location"] == "India" and b["pageNumber"] == 0 and b["keywords"] == "security"
    assert [c[1]["pageNumber"] for c in calls if c[1]["keywords"] == "security"] == [0, 1]
    j = got[0]
    assert j.url == "https://jobs.bt.com/BTGroup/job/Security-Analyst/1000-en_GB"
    assert j.location == "Bangalore, IN" and j.posted_at == "2026-12-05"   # a known Indian city: left as is


def test_json_unknown_city_with_IN_code_gets_india(monkeypatch):
    import src.http_client as H
    monkeypatch.setattr(H, "post_json", lambda url, body, **kw: {"jobSearchResult": [resp(1, locs=("Mangalore, KA, IN",), brand=None)], "totalJobs": 1}
                        if body["keywords"] == "security" else {"jobSearchResult": [], "totalJobs": 0})
    (j,) = SF.fetch(BT)
    assert j.location == "Mangalore, KA, IN (India)"
    assert j.url == "https://jobs.bt.com/job/Security-Analyst/1001-en_GB"     # no brandUrl: no brand segment


def test_json_link_without_brand_and_short_dates():
    assert SF._json_date("12/5/26") == "2026-12-05"         # M/d/yy
    assert SF._json_date("05/12/2026") == "2026-12-05"      # dd/MM/yyyy
    assert SF._json_date("not a date") == ""


def test_json_refused_falls_back_to_html(monkeypatch):
    import src.http_client as H

    def refuse(url, body, **kw):
        raise HttpError("HTTP 401 for json")
    monkeypatch.setattr(H, "post_json", refuse)
    page = ('<tr class="data-row"><td><a href="/job/Bangalore-SOC-Analyst/12345678/" class="jobTitle-link">'
            'SOC Analyst</a><span class="jobLocation">Bangalore, IN</span></td></tr>')
    monkeypatch.setattr(SF, "get_text", lambda url, **kw: page if "/search/" in url else "")
    monkeypatch.setattr(SF, "robots_allows", lambda u, f: False)
    got = list(SF.fetch(BT))
    assert [j.source_id for j in got] == ["12345678"]


TILES = """<ul>
<li class="job-tile job-id-111"><a class="jobTitle-link" href="/job/Pune-Security-Engineer/11111111/">Security Engineer</a>
<div id="job-11111111-desktop-section-city-value">Pune</div></li>
<li class="job-tile"><a class="jobTitle-link" href="/job/Pune-Security-Engineer/11111111/">Security Engineer</a>
<div id="job-11111111-mobile-section-city-value">Pune</div></li>
<li class="job-tile"><a href="/job/Munich-Security-Engineer/22222222/" class="jobTitle-link">Security Engineer</a>
<div id="job-22222222-desktop-section-city-value">Munich</div></li></ul>"""


def test_tiles_dedupe_and_city():
    rows = SF.parse_tiles(TILES, "https://careers.tataautocomp.com")
    assert [(r["id"], r["location"]) for r in rows] == [("11111111", "Pune"), ("22222222", "Munich")]
    assert rows[0]["url"] == "https://careers.tataautocomp.com/job/Pune-Security-Engineer/11111111/"


def test_tile_site_without_location_search(monkeypatch):
    """Tata AutoComp: no locationsearch=India; the location rule drops Munich and keeps Pune."""
    urls = []

    def get(url, **kw):
        urls.append(url)
        return TILES if "/search/" in url else ""
    monkeypatch.setattr(SF, "get_text", get)
    monkeypatch.setattr(SF, "robots_allows", lambda u, f: False)
    co = Company(name="Tata AutoComp", ats="successfactors", slug="t", sf_url="https://careers.tataautocomp.com",
                 sf_location_search=False)
    jobs = list(SF.fetch(co))
    assert "locationsearch" not in urls[0]
    m = Matcher(MatchConfig(keywords=["security engineer"], product_keywords=[], max_experience_years=3))
    assert [j.location for j in jobs if m.evaluate(j)] == ["Pune"]


def test_table_row_with_attributes_before_class():
    page = ('<tr id="r1" class="data-row clickable"><td><a href="/job/Mumbai-SOC-Analyst/33333333/" '
            'class="jobTitle-link">SOC Analyst</a><span class="jobLocation">Mumbai, IN</span></td></tr>')
    assert [r["id"] for r in SF.parse_rows(page, "https://careers.maxlifeinsurance.com")] == ["33333333"]


def test_loaders_pass_new_fields(tmp_path):
    import scripts.validate_companies as V
    f = tmp_path / "c.yaml"
    f.write_text("companies:\n  - name: BT\n    ats: successfactors\n    slug: bt\n    sf_url: https://jobs.bt.com\n"
                 "    sf_json_locale: en_GB\n  - name: TA\n    ats: successfactors\n    slug: ta\n"
                 "    sf_url: https://x\n    sf_location_search: false\n", "utf-8")
    a, b = V._load(f, only_enabled=False)
    assert a.sf_json_locale == "en_GB" and a.sf_location_search is True and b.sf_location_search is False


def test_json_india_label_per_location_entry(monkeypatch):
    import src.http_client as H
    monkeypatch.setattr(H, "post_json", lambda url, body, **kw: {"jobSearchResult": [resp(1, locs=("Mangalore, KA, IN", "Berlin, DE"))], "totalJobs": 1}
                        if body["keywords"] == "security" else {"jobSearchResult": [], "totalJobs": 0})
    (j,) = SF.fetch(BT)
    assert j.location == "Mangalore, KA, IN (India); Berlin, DE"


def test_json_error_after_jobs_is_raised_not_swallowed(monkeypatch):
    """Once JSON jobs came back, a later failure is an error (partial results are kept upstream)."""
    import src.http_client as H

    def fake(url, body, **kw):
        if body["keywords"] == "security":
            return {"jobSearchResult": [resp(1)], "totalJobs": 1}
        raise HttpError("HTTP 500")
    monkeypatch.setattr(H, "post_json", fake)
    got = []
    with pytest.raises(HttpError):
        for j in SF.fetch(BT):
            got.append(j)
    assert len(got) == 1



def test_json_reply_error_names_the_keys_that_came_back(monkeypatch):
    """2026-12-23: validate said only 'no jobSearchResult' for BT, Danfoss, Worldline; show what came back."""
    import src.http_client as H
    reply = {"error": "Bad Request", "message": "x", "path": "/services/recruiting/v1/jobs", "status": 400, "totalJobs": 0}
    monkeypatch.setattr(H, "post_json", lambda url, body, **kw: reply)
    monkeypatch.setattr(SF, "get_text", lambda url, **kw: "<html>nothing here</html>")
    with pytest.raises(HttpError) as e:
        list(SF.fetch(BT))
    msg = str(e.value)
    # validate prints only the first 160 characters (scripts/validate_companies.py): the keys must be in them
    assert "['error', 'message', 'path', 'status', 'totalJobs']" in msg[:160]
    assert "layout not recognised" in msg                      # the HTML fallback's reason is kept too


def test_json_reply_that_is_not_an_object_names_its_type(monkeypatch):
    import src.http_client as H
    monkeypatch.setattr(H, "post_json", lambda url, body, **kw: [1, 2])
    monkeypatch.setattr(SF, "get_text", lambda url, **kw: "<html>nothing here</html>")
    with pytest.raises(HttpError) as e:
        list(SF.fetch(BT))
    assert "reply keys list" in str(e.value)[:160]


def _real(name):
    return (Path(__file__).parent / "fixtures" / name).read_text("utf-8")


def test_links_that_start_with_a_brand_real_page():
    rows = SF.parse_rows(_real("sf_nomura_search.html"), "https://careers.nomura.com")
    assert [(r["id"], r["title"], r["location"]) for r in rows] == [
        ("1441155800", "Principal Production Services", "Mumbai, IN"), ("1441155500", "Lead Support Analyst", "Mumbai, IN")]
    assert rows[0]["url"] == "https://careers.nomura.com/Nomura/job/Mumbai-Principal-Production-Services/1441155800/"


def test_tiles_with_longer_class_and_a_location_field_real_page():
    tiles = SF.parse_tiles(_real("sf_hsbc_tiles.html"), "https://apply.careers.hsbc.com")
    assert [(t["id"], t["title"]) for t in tiles] == [
        ("1380786257", "Vice President, Chief Information Security Officer, GIFT"), ("1380530757", "Cybersecurity Specialist")]
    assert tiles[1]["location"].startswith("Mumbai") and ", IN" in tiles[1]["location"]
