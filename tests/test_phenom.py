"""Phenom reader (2026-12-22). Replies are shaped from the requests/replies Prashant captured in
Chrome (field names as he described them; no raw reply saved yet). No network."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.adapters import phenom as P  # noqa: E402
from src.matcher import MatchConfig, Matcher  # noqa: E402
from src.models import Company  # noqa: E402

PG = dict(host="www.pgcareers.com", path="/in/en", refnum="PGBPGNGLOBAL", lang="en_in", country="in", india="India")
ROCHE = dict(host="careers.roche.com", path="/global/en", refnum="ROCHGLOBAL", lang="en_global", country="global",
             india="India", id_field="jobSeqNo")


def co(cfg, name="P&G"):
    return Company(name=name, ats="phenom", slug="x", phenom=cfg)


def reply(jobs, total):
    return {"refineSearch": {"totalHits": total, "data": {"jobs": jobs}}}


def job(i, title="Security Engineer", loc="Hyderabad, Telangana, India", multi=None, posted="2026-12-20T10:00:00.000+0000"):
    return {"jobId": f"R{i}", "jobSeqNo": f"SEQ{i}", "title": title, "cityStateCountry": loc,
            "multi_location": multi or [loc], "postedDate": posted}


def test_request_body_and_paging(monkeypatch):
    calls = []
    pages = [reply([job(i) for i in range(50)], 60), reply([job(i) for i in range(50, 60)], 60)]

    def fake(url, body, **kw):
        calls.append((url, body))
        return pages[len(calls) - 1]
    monkeypatch.setattr(P, "post_json", fake)
    got = list(P.fetch(co(PG)))
    assert len(got) == 60 and len(calls) == 2
    url, b = calls[0]
    assert url == "https://www.pgcareers.com/widgets"
    assert b["refNum"] == "PGBPGNGLOBAL" and b["lang"] == "en_in" and b["country"] == "in"
    assert b["selected_fields"] == {"country": ["India"]} and b["ddoKey"] == "refineSearch"
    assert b["size"] == 50 and b["keywords"] == "" and b["pageName"] == "search-results"
    assert [c[1]["from"] for c in calls] == [0, 50]


def test_job_fields_and_link(monkeypatch):
    monkeypatch.setattr(P, "post_json", lambda url, body, **kw: reply([job(7, title="Cyber Security Analyst (SOC)")], 1))
    (j,) = P.fetch(co(PG))
    assert j.url == "https://www.pgcareers.com/in/en/job/R7/Cyber-Security-Analyst-SOC"
    assert j.source_id == "R7" and j.posted_at == "2026-12-20" and j.location == "Hyderabad, Telangana, India"


def test_jobseqno_sites_use_it_in_links(monkeypatch):
    monkeypatch.setattr(P, "post_json", lambda url, body, **kw: reply([job(3)], 1))
    (j,) = P.fetch(co(ROCHE, "Roche"))
    assert j.url == "https://careers.roche.com/global/en/job/SEQ3/Security-Engineer" and j.source_id == "SEQ3"


def test_multi_location_led_elsewhere_is_judged_by_the_location_rule(monkeypatch):
    """Roche: the India filter also returns jobs led from another country with India as an extra place."""
    jobs = [job(1, loc="Basel, Switzerland", multi=["Basel, Switzerland", "Pune, Maharashtra, India"]),
            job(2, loc="Basel, Switzerland", multi=["Basel, Switzerland", "Madrid, Spain"])]
    monkeypatch.setattr(P, "post_json", lambda url, body, **kw: reply(jobs, 2))
    got = {j.source_id: j for j in P.fetch(co(ROCHE, "Roche"))}
    assert got["SEQ1"].location == "Basel, Switzerland; Pune, Maharashtra, India"
    m = Matcher(MatchConfig(keywords=["security engineer"], product_keywords=[], max_experience_years=3))
    assert m.evaluate(got["SEQ1"]) is True          # open in India too: kept
    assert m.evaluate(got["SEQ2"]) is False         # no India place at all: dropped


def test_empty_reply_stops(monkeypatch):
    monkeypatch.setattr(P, "post_json", lambda url, body, **kw: reply([], 0))
    assert list(P.fetch(co(PG))) == []


def test_missing_config_is_an_error():
    with pytest.raises(ValueError):
        list(P.fetch(co({"host": "x"})))


def test_registered_and_loaded_from_config(tmp_path):
    from src.adapters import _REGISTRY
    import scripts.validate_companies as V
    assert _REGISTRY["phenom"] is P.fetch
    f = tmp_path / "c.yaml"
    f.write_text("companies:\n  - name: P&G\n    ats: phenom\n    slug: pg\n    phenom: {host: www.pgcareers.com, "
                 "path: /in/en, refnum: PGBPGNGLOBAL, lang: en_in, country: in, india: India}\n", "utf-8")
    assert V._load(f, only_enabled=False)[0].phenom["refnum"] == "PGBPGNGLOBAL"


def test_main_loader_passes_phenom(tmp_path, monkeypatch):
    import src.main as M
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "companies.yaml").write_text(
        "companies:\n  - name: Roche\n    ats: phenom\n    slug: roche\n    phenom: {host: careers.roche.com, "
        "path: /global/en, refnum: ROCHGLOBAL, lang: en_global, country: global, india: India, id_field: jobSeqNo}\n", "utf-8")
    monkeypatch.setattr(M, "ROOT", tmp_path)
    (c,) = M.load_companies()
    assert c.phenom["id_field"] == "jobSeqNo" and c.where == "github"


def test_short_pages_lose_no_jobs(monkeypatch):
    """Review 2026-12-22: a site that sends 20 per page (asked for 50) must not skip jobs 20-49."""
    calls = []

    def fake(url, body, **kw):
        calls.append(body["from"])
        start = body["from"]
        return reply([job(i) for i in range(start, min(start + 20, 45))], 45)
    monkeypatch.setattr(P, "post_json", fake)
    assert len(list(P.fetch(co(PG)))) == 45 and calls == [0, 20, 40]


def test_reply_without_refinesearch_is_an_error(monkeypatch):
    monkeypatch.setattr(P, "post_json", lambda url, body, **kw: {"status": "ok"})
    with pytest.raises(ValueError):
        list(P.fetch(co(PG)))


def test_ind_country_code_and_missing_location(monkeypatch):
    monkeypatch.setattr(P, "post_json", lambda url, body, **kw: reply(
        [job(1, loc="Mangalore, IND", multi=["Mangalore, IND"]), {"jobId": "R2", "title": "SOC Analyst"}], 2))
    a, b = P.fetch(co(PG))
    assert a.location == "Mangalore, India" and b.location == "India"


def test_real_config_entries_load():
    import yaml
    import scripts.validate_companies as V
    root = Path(__file__).resolve().parent.parent
    ph = [c for f in ("companies.yaml", "candidates.yaml")      # live since 2026-12-23
          for c in V._load(root / "config" / f, only_enabled=False) if c.ats == "phenom"]
    assert {c.name for c in ph} >= {"Procter & Gamble", "Walt Disney", "Roche", "Snowflake"}
    for c in ph:
        P._cfg(c)                                    # every block has all settings


def test_a_big_board_is_read_to_the_end(monkeypatch):
    # IDFC FIRST Bank listed 1,380 India jobs on 2026-12-25; reading stopped at 1,000
    monkeypatch.setattr(P, "post_json", lambda url, body, **kw: reply([job(i) for i in range(body["from"], min(body["from"] + 50, 1380))], 1380))
    cfg = dict(host="careers.x.com", path="/in/en", refnum="R", lang="en_in", country="in", india="India")
    assert len(list(P.fetch(co(cfg)))) == 1380
