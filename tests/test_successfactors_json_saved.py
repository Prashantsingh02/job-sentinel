"""SuccessFactors JSON search checked against real replies saved from the owner's Chrome (2026-12-23):
tests/fixtures/sf_json_{bt,danfoss,worldline}.json (keyword "security", India; BT and Worldline: first 3 of the
list as saved; Danfoss complete; Danfoss's second job had its coordinates cut short in the saved file, so only the
"value" of each is kept there; the reader doesn't use that field). No network."""
import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.adapters import successfactors as SF  # noqa: E402
from src.matcher import location_ok  # noqa: E402
from src.models import Company  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures"


def candidate(name):
    entries = []
    for f in ("companies.yaml", "candidates.yaml"):        # live since 2026-12-23; was a candidate
        entries += yaml.safe_load((ROOT / "config" / f).read_text(encoding="utf-8"))["companies"] or []
    for c in entries:
        if c["name"] == name:
            return Company(name=c["name"], ats=c["ats"], slug=c["slug"], sf_url=c["sf_url"],
                           sf_json_locale=c["sf_json_locale"])
    raise AssertionError(name)


def run(monkeypatch, company, fixture):
    import src.http_client as H
    saved = json.loads((FIX / fixture).read_text(encoding="utf-8"))
    bodies = []

    def fake(url, body, **kw):
        bodies.append(body)
        if body["keywords"] == "security" and body["pageNumber"] == 0:
            return saved
        return {"totalJobs": 0}                  # what the site sends when nothing matches
    monkeypatch.setattr(H, "post_json", fake)
    monkeypatch.setattr(SF, "get_text", lambda url, **kw: (_ for _ in ()).throw(AssertionError("HTML search used")))
    return list(SF.fetch(company)), bodies


def test_bt(monkeypatch):
    jobs, bodies = run(monkeypatch, candidate("BT Group"), "sf_json_bt.json")
    assert bodies[0]["locale"] == "en_GB" and bodies[0]["location"] == "India"
    assert [j.source_id for j in jobs] == ["64025", "65590", "65484"]
    j = jobs[0]
    assert j.title == "Security Professional"
    assert j.url == "https://jobs.bt.com/BT/job/Security-Professional/64025-en_GB"   # the page's own link
    assert j.posted_at == "2026-12-22"                                              # dd/MM/yyyy
    assert all(location_ok(j)[0] for j in jobs)


def test_danfoss_link_as_given_and_IND_places(monkeypatch):
    jobs, bodies = run(monkeypatch, candidate("Danfoss"), "sf_json_danfoss.json")
    assert bodies[0]["locale"] == "en_GB"
    a, b = jobs
    assert a.title == "Senior Product Owner, BI & Analytics"
    # no brandUrl: no brand segment; urlTitle used as the site gives it (already escaped)
    assert a.url == "https://jobs.danfoss.com/job/Senior-Product-Owner%2C-BI-&amp;-Analytics/52032-en_GB"
    assert a.posted_at == "2026-12-23"
    assert a.location == "Sofia, BGR; Oragadam, IND (India); Pune, IND (India)"   # trimmed, every entry kept
    assert b.location.startswith("Grodzisk Mazowiecki, POL; Ljubljana, SVN; Oragadam, IND (India)")
    assert location_ok(a)[0] and location_ok(b)[0]


def test_ind_only_unknown_city_passes_location_rule(monkeypatch):
    """A Danfoss job listed only at "Oragadam, IND" (no known city word) used to fail the India rule."""
    import src.http_client as H
    r = {"response": {"id": "9", "unifiedStandardTitle": "Security Engineer", "urlTitle": "Security-Engineer",
                      "unifiedStandardStart": "23/12/2026", "jobLocationShort": ["Oragadam, IND    "]}}
    monkeypatch.setattr(H, "post_json", lambda url, body, **kw: {"totalJobs": 1, "jobSearchResult": [r]}
                        if body["keywords"] == "security" else {"totalJobs": 0})
    (j,) = SF.fetch(candidate("Danfoss"))
    assert j.location == "Oragadam, IND (India)" and location_ok(j)[0]
    assert SF.IND_CODE.search("Bergen, IND, NOR") and not SF.IND_CODE.search("Indore, MP")


def test_worldline_month_first_dates(monkeypatch):
    jobs, bodies = run(monkeypatch, candidate("Worldline"), "sf_json_worldline.json")
    assert bodies[0]["locale"] == "en_US"
    assert [j.posted_at for j in jobs] == ["2026-10-21", "2026-11-16", "2026-12-18"]   # M/d/yy
    assert jobs[2].title == "C++ Developer"
    assert jobs[2].url == "https://jobs.worldline.com/default/job/C%2B%2B-Developer/305464-en_US"
    assert jobs[1].location == "India-Pune; Sweden-Stockholm"
    assert all(location_ok(j)[0] for j in jobs)


def test_reply_without_list_is_zero_jobs_not_an_error(monkeypatch):
    """{"totalJobs": 0} (nothing matched / wrong locale / facetingOnly) is 0 jobs: no error, no HTML search."""
    import src.http_client as H
    monkeypatch.setattr(H, "post_json", lambda url, body, **kw: {"totalJobs": 0})
    monkeypatch.setattr(SF, "get_text", lambda url, **kw: (_ for _ in ()).throw(AssertionError("HTML search used")))
    assert list(SF.fetch(candidate("BT Group"))) == []


def test_ind_state_only_place_is_labelled(monkeypatch):
    """Every IND entry is labelled, so a state-only place ("Gujarat, IND") passes the unchanged India rule."""
    import src.http_client as H
    r = {"response": {"id": "8", "unifiedStandardTitle": "Security Engineer", "urlTitle": "Security-Engineer",
                      "unifiedStandardStart": "23/12/2026", "jobLocationShort": ["Gujarat, IND    "]}}
    monkeypatch.setattr(H, "post_json", lambda url, body, **kw: {"totalJobs": 1, "jobSearchResult": [r]}
                        if body["keywords"] == "security" else {"totalJobs": 0})
    (j,) = SF.fetch(candidate("Danfoss"))
    assert j.location == "Gujarat, IND (India)" and location_ok(j)[0]


def test_other_reply_without_list_is_still_an_error(monkeypatch):
    """Only totalJobs 0 means no jobs; {"totalJobs": 5} without a list, or {}, is an unknown shape: error, HTML tried."""
    import pytest
    import src.http_client as H
    from src.http_client import HttpError
    for reply in ({"totalJobs": 5}, {}):
        monkeypatch.setattr(H, "post_json", lambda url, body, **kw: reply)
        monkeypatch.setattr(SF, "get_text", lambda url, **kw: "<html>nothing</html>")
        with pytest.raises(HttpError) as e:
            list(SF.fetch(candidate("BT Group")))
        assert "JSON reply keys" in str(e.value)[:160] and "then HTML search" in str(e.value)
