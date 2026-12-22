"""Spire2Grow reader (2026-12-22): replies shaped from the request/reply Prashant captured in Chrome
(described, no raw reply saved yet). No network."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.adapters import spire2grow as S  # noqa: E402
from src.matcher import MatchConfig, Matcher  # noqa: E402
from src.models import Company  # noqa: E402

MYNTRA = Company(name="Myntra", ats="spire2grow", slug="myntra",
                 spire2grow={"workspace": "MYNTRA-93as3", "link": "https://jobs.myntra.com/jobs/{id}"})


def ent(i, title="Security Engineer", loc="Bengaluru, Karnataka, India", ms=1797724800000):
    return {"displayId": f"MYN{i}", "jobTitle": title, "jobLocation": [{"fqLocationName": loc}],
            "jobPosting": {"startDate": ms}}


def test_request_reply_and_paging(monkeypatch):
    calls = []

    def fake(url, params=None, headers=None, **kw):
        calls.append((url, params, headers))
        p = params["page"]
        return {"entities": [ent(i) for i in range((p - 1) * 100, min(p * 100, 150))], "total": 150}
    monkeypatch.setattr(S, "get_json", fake)
    got = list(S.fetch(MYNTRA))
    assert len(got) == 150 and [c[1]["page"] for c in calls] == [1, 2]
    url, params, hdr = calls[0]
    assert url == "https://io.spire2grow.com/ies/v1/p/requisition/_search"
    assert params == {"page": 1, "size": 100, "selectedSortOrder": "desc", "selectedSortField": "postedOn"}
    assert hdr["WorkspaceId"] == "MYNTRA-93as3" and hdr["language"] == "en"
    assert hdr["Content-Type"] == "application/json"
    assert hdr["workflowId"].startswith("WFU_") and hdr["workflowId"].endswith("000") and len(hdr["workflowId"]) == 4 + 16
    j = got[0]
    assert j.url == "https://jobs.myntra.com/jobs/MYN0" and j.location == "Bengaluru, Karnataka, India"
    assert j.posted_at == "2026-12-20" and j.source_id == "MYN0"


def test_matcher_keeps_india_security_jobs(monkeypatch):
    monkeypatch.setattr(S, "get_json", lambda *a, **k: {"entities": [ent(1), ent(2, loc="Singapore")], "total": 2})
    m = Matcher(MatchConfig(keywords=["security engineer"], product_keywords=[], max_experience_years=3))
    assert [j.source_id for j in S.fetch(MYNTRA) if m.evaluate(j)] == ["MYN1"]


def test_odd_reply_and_bad_config():
    with pytest.raises(ValueError):
        list(S.fetch(Company(name="X", ats="spire2grow", slug="x", spire2grow={"workspace": "W"})))


def test_reply_without_entities_is_an_error(monkeypatch):
    monkeypatch.setattr(S, "get_json", lambda *a, **k: {"error": "bad workspace"})
    with pytest.raises(ValueError):
        list(S.fetch(MYNTRA))


def test_registered_and_loaded(tmp_path):
    from src.adapters import _REGISTRY
    import scripts.validate_companies as V
    assert _REGISTRY["spire2grow"] is S.fetch
    f = tmp_path / "c.yaml"
    f.write_text('companies:\n  - name: Myntra\n    ats: spire2grow\n    slug: myntra\n    spire2grow: '
                 '{workspace: MYNTRA-93as3, link: "https://jobs.myntra.com/jobs/{id}"}\n', "utf-8")
    assert V._load(f, only_enabled=False)[0].spire2grow["workspace"] == "MYNTRA-93as3"


def test_short_pages_lose_no_jobs(monkeypatch):
    """Review 2026-12-22: a server that sends 50 per page (asked for 100) must not lose jobs."""
    def fake(url, params=None, headers=None, **kw):
        p = params["page"]
        return {"entities": [ent(i) for i in range((p - 1) * 50, min(p * 50, 220))], "total": 220}
    monkeypatch.setattr(S, "get_json", fake)
    assert len(list(S.fetch(MYNTRA))) == 220

