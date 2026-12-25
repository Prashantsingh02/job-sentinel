"""Comeet and Jobvite readers against trimmed copies of the real pages (2026-12-25)."""
from pathlib import Path

import pytest

from src.adapters import _REGISTRY, PartialScanError, comeet, fetch_jobs, jobvite, sitemap
from src.http_client import HttpError
from src.main import load_companies, load_settings
from src.matcher import Matcher, location_ok
from src.models import Company, Job

FIX = Path(__file__).parent / "fixtures"
UPWIND = Company("Upwind", "comeet", "upwind/49.004")
CORALOGIX = Company("Coralogix", "comeet", "coralogix/06.004")
VARONIS = Company("Varonis", "jobvite", "varonis")


def page(name):
    return (FIX / name).read_text("utf-8")


def matcher():
    return Matcher(load_settings(None)[0])


# ---- Comeet ----
def comeet_jobs(monkeypatch, company, name):
    asked = []
    monkeypatch.setattr(comeet, "get_text", lambda url, **k: asked.append(url) or page(name))
    jobs = {j.source_id: j for j in _REGISTRY["comeet"](company)}
    assert asked == [f"https://www.comeet.com/jobs/{company.slug}"]      # one request, no job pages
    return jobs


def test_comeet_reads_job(monkeypatch):
    j = comeet_jobs(monkeypatch, CORALOGIX, "comeet_coralogix.html")["8A.25C"]
    assert (j.title, j.location, j.remote) == ("SRC Security Consultant", "Gurugram, India", False)
    assert j.url == "https://www.comeet.com/jobs/coralogix/06.004/src-security-consultant/8A.25C"
    assert j.posted_at == "2026-12-25" and j.date_is_posting is False     # "last changed", never re-alerts
    assert "3+ years" in " ".join(j.description.split()) and "<" not in j.description
    assert matcher().evaluate(j) and j.experience_note == "min 3 yrs"


def test_comeet_indiana_is_not_india(monkeypatch):
    j = comeet_jobs(monkeypatch, CORALOGIX, "comeet_coralogix.html")["24.67A-F3.705"]
    assert j.location == "Indianapolis, IN, US, Hybrid" and not location_ok(j)[0]


def test_comeet_locations(monkeypatch):
    jobs = comeet_jobs(monkeypatch, UPWIND, "comeet_upwind.html")
    assert jobs["4E.17D"].location == "India"                              # not "India, India"
    assert jobs["47.67D"].remote and not location_ok(jobs["47.67D"])[0]    # remote, Singapore only
    assert jobs["D1.77A"].location == ""                                   # "location": null


def test_comeet_hybrid_reaches_the_ranking():
    loc = {"name": "Gurugram", "country": "IN"}
    j = Job("Coralogix", "SOC Analyst", "u", location=comeet._location(loc, "Hybrid"), description="SOC")
    assert j.location == "Gurugram, India, Hybrid" and matcher().evaluate(j) and "hybrid" in j.location_note


def test_comeet_layout_change_is_an_error(monkeypatch):
    for bad in ("<html>moved</html>", "COMPANY_POSITIONS_DATA = {};", "COMPANY_POSITIONS_DATA = [oops"):
        monkeypatch.setattr(comeet, "get_text", lambda url, **k: bad)
        with pytest.raises(HttpError):
            list(comeet.fetch(UPWIND))


# ---- Jobvite ----
def varonis_jobs(monkeypatch, detail):
    opened = []
    monkeypatch.setattr(jobvite, "get_text", lambda url, **k: page("jobvite_varonis_search.html"))
    monkeypatch.setattr(jobvite, "_polite_get", lambda url: opened.append(url.rsplit("/", 1)[-1]) or detail(url))
    return {j.source_id: j for j in _REGISTRY["jobvite"](VARONIS)}, opened


def test_jobvite_reads_list_and_job(monkeypatch):
    jobs, opened = varonis_jobs(monkeypatch, lambda u: page("jobvite_varonis_job_mdr_engineer.html"))
    assert len(jobs) == 30
    j = jobs["oJyCAfwd"]
    assert (j.title, j.department, j.location) == ("MDR Security Engineer", "MDDR", "India")
    assert j.url == "https://jobs.jobvite.com/varonis/job/oJyCAfwd" and j.posted_at == ""
    assert "SOAR playbooks" in j.description and "<" not in j.description
    assert not matcher().evaluate(j) and "4+" in j.experience_note        # asks 4+ years
    assert jobs["o5zVAfwT"].title == "Detection & Response Engineer"
    assert "oJyCAfwd" in opened and "o5zVAfwT" not in opened              # Israel: page not opened


def test_jobvite_several_places_come_from_the_job_page(monkeypatch):
    jobs, opened = varonis_jobs(monkeypatch, lambda u: page("jobvite_varonis_job_two_places.html"))
    assert "oIQ3AfwV" in opened
    assert jobs["oIQ3AfwV"].location == "United States; Morrisville, North Carolina"


def test_jobvite_job_closed_since_the_list_is_left_out(monkeypatch):
    assert jobvite.parse_job(page("jobvite_varonis_job_closed.html")) is None
    jobs, _ = varonis_jobs(monkeypatch, lambda u: page("jobvite_varonis_job_closed.html"))
    assert "oJyCAfwd" not in jobs and "o5zVAfwT" in jobs


@pytest.mark.parametrize("broken", ["503", "layout"])
def test_jobvite_failed_job_page_keeps_jobs_and_reports_failure(monkeypatch, broken):
    def detail(url):
        if broken == "503":
            raise HttpError("503")
        return "<html>new layout</html>"
    monkeypatch.setattr(jobvite, "get_text", lambda url, **k: page("jobvite_varonis_search.html"))
    monkeypatch.setattr(jobvite, "_polite_get", detail)
    with pytest.raises(PartialScanError) as e:        # "2 Locations" could be India: never a silent loss
        fetch_jobs(VARONIS)
    jobs = {j.source_id: j for j in e.value.jobs}
    assert len(jobs) == 30 and jobs["oJyCAfwd"].location == "India"
    assert "Junior Security Analyst" in str(e.value)


@pytest.mark.parametrize("name,total,jid,want", [
    ("forescout", 24, "o159BfwA", ("Senior Software Engineer", "", "Pune, India")),              # table
    ("aryaka", 9, "ooSLzfwk", ("Architect", "", "Bengaluru, Karnataka")),                        # no <span>
    ("exabeam", 12, "owO9BfwO", ("Account Development Representative", "Marketing", "Mexico City, Mexico")),
    ("exabeam", 12, "orQ2AfwD", ("Technical Support Engineer (Mexico City)", "Customer Success", "2 Locations")),
])
def test_jobvite_other_list_layouts(name, total, jid, want):
    count, rows = jobvite.parse_list(page(f"jobvite_{name}_search.html"))
    assert count == total == len(rows) == len({r["id"] for r in rows})
    row = next(r for r in rows if r["id"] == jid)
    assert (row["title"], row["department"], row["location"]) == want
    assert row["url"] == f"https://jobs.jobvite.com/{name}/job/{jid}"
    assert all(r["title"] and r["location"] and "<" not in r["title"] + r["location"] for r in rows)


def test_jobvite_total_with_thousands_separator():
    assert jobvite.parse_list("Showing 1-50 of 1,234")[0] == 1234


def _rows(ids, shown, total):
    return f"Showing {shown} of {total}" + "".join(
        f'<a href="/x/job/{i}"><div class="jv-job-list-name">Cook</div>'
        f'<div class="jv-job-list-location"><span>Ops</span><span>Oslo, Norway</span></div></a>' for i in ids)


def test_jobvite_pages_until_the_total(monkeypatch):
    pages = {"0": _rows([f"a{n}" for n in range(50)], "1-50", 60), "1": _rows([f"b{n}" for n in range(10)], "51-60", 60)}
    monkeypatch.setattr(jobvite, "get_text", lambda url, **k: pages[url.rsplit("p=", 1)[1]])
    assert len(list(jobvite.fetch(Company("X", "jobvite", "x")))) == 60


def test_jobvite_missing_jobs_or_layout_change_is_an_error(monkeypatch):
    for bad in ("<html>moved</html>", "Showing 1-30 of 30 <p>new layout</p>"):
        monkeypatch.setattr(jobvite, "get_text", lambda url, **k: bad)
        with pytest.raises(HttpError):
            list(jobvite.fetch(VARONIS))


# ---- config ----
def test_five_strong_fits_are_live():
    live = {c.name: c for c in load_companies()}
    assert [(live[n].ats, live[n].where) for n in ("DigitalOcean", "Varonis", "Upwind", "Coralogix", "Exaforce")] == [
        ("greenhouse", "github"), ("jobvite", "github"), ("comeet", "github"), ("comeet", "github"), ("sitemap", "github")]


def test_exaforce_india_job_page_is_read_as_india():
    """Real page (trimmed): its JobPosting says only "addressCountry": "IN"."""
    info = sitemap.parse_job_page(page("exaforce_mdr_manager.html"))
    assert info["location"].endswith("India") and info["posted"]
    assert location_ok(Job("Exaforce", "SOC Analyst", "u", location=info["location"]))[0]


def test_exaforce_pattern_takes_english_job_pages_only(monkeypatch):
    c = next(c for c in load_companies() if c.name == "Exaforce")
    base = "https://www.exaforce.com"
    urls = [base + p for p in ("/careers", "/careers/mdr-manager", "/ja-jp/careers/mdr-manager", "/blog/careers")]
    xml = "<urlset>" + "".join(f"<url><loc>{u}</loc></url>" for u in urls) + "</urlset>"
    monkeypatch.setattr(sitemap, "get_text", lambda url, **k: xml)
    assert [u for u, _, _ in sitemap.list_job_urls(c)] == [base + "/careers/mdr-manager"]
