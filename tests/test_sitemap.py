"""Sitemap reader for company-branded careers sites (no network)."""
import sys
import urllib.robotparser
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.adapters import sitemap as S  # noqa: E402
from src.models import Company  # noqa: E402

URLSET = """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
 <url><loc>https://careers.x.com/jobs/</loc></url>
 <url><loc>https://careers.x.com/jobs/security-engineer/</loc><lastmod>2026-12-05T10:00:00+00:00</lastmod></url>
 <url><loc>https://careers.x.com/jobs/senior-sales-engineer/</loc></url>
 <url><loc>https://careers.x.com/jobs/soc-analyst-2/</loc></url>
</urlset>"""
INDEX = """<?xml version="1.0"?><sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
 <sitemap><loc>https://careers.x.com/jobs-sitemap.xml</loc></sitemap></sitemapindex>"""
JSONLD = """<html><head><script type="application/ld+json">{"@context":"https://schema.org","@type":"JobPosting",
 "title":"Security Engineer","datePosted":"2026-12-04","description":"<p>2 years of experience.</p>",
 "jobLocation":{"@type":"Place","address":{"addressLocality":"Bengaluru","addressCountry":"India"}}}</script>
</head><body>x</body></html>"""


def test_parse_sitemap_urlset_and_index():
    urls, children = S.parse_sitemap(URLSET)
    assert children == [] and urls[1] == ("https://careers.x.com/jobs/security-engineer/", "2026-12-05T10:00:00+00:00")
    urls, children = S.parse_sitemap(INDEX)
    assert urls == [] and children == ["https://careers.x.com/jobs-sitemap.xml"]


def test_slug_to_text():
    assert S.slug_to_text("senior-solution-consultant-2") == "Senior Solution Consultant"
    assert S.slug_to_text("staff-engineer-agentic-systems-quality-engineering") == \
        "Staff Engineer Agentic Systems Quality Engineering"


def test_parse_job_page_jsonld_and_fallback():
    info = S.parse_job_page(JSONLD)
    assert info["title"] == "Security Engineer" and info["location"] == "Bengaluru, India"
    assert info["posted"] == "2026-12-04" and "2 years" in info["description"]
    fb = S.parse_job_page('<html><head><meta property="og:title" content="SOC Analyst | X Careers"></head>'
                          '<body><p>Pune, India. 1-3 years experience.</p></body></html>')
    assert fb["title"] == "SOC Analyst" and "1-3 years" in fb["description"]


@pytest.fixture
def site(monkeypatch):
    pages = []

    def fake_get_text(url, **kw):
        if url.endswith("robots.txt"):
            return "User-agent: *\nCrawl-delay: 0\nDisallow: /jobs/soc-analyst-2/\n"
        if url.endswith(".xml"):
            return URLSET
        pages.append(url)
        return JSONLD
    monkeypatch.setattr(S, "get_text", fake_get_text)
    monkeypatch.setattr(S, "DEFAULT_DELAY", 0)
    monkeypatch.setattr(S, "_robots", {})
    return pages


def test_fetch_opens_only_relevant_allowed_pages(site):
    co = Company(name="X", ats="sitemap", slug="x", sitemap_url="https://careers.x.com/jobs-sitemap.xml",
                 job_url_pattern=r"/jobs/(?P<title>[^/]+)/$")
    jobs = list(S.fetch(co))
    assert [j.source_id for j in jobs] == ["https://careers.x.com/jobs/security-engineer",
                                           "https://careers.x.com/jobs/senior-sales-engineer",
                                           "https://careers.x.com/jobs/soc-analyst-2"]
    # sales title: never opened; soc-analyst: disallowed by robots.txt; only security-engineer opened
    assert site == ["https://careers.x.com/jobs/security-engineer/"]
    se = jobs[0]
    assert se.location == "Bengaluru, India" and se.posted_at == "2026-12-04" and "2 years" in se.description


def test_city_from_url_decides_before_opening():
    # a city taken from the URL that fails the India/remote policy means the page is never opened
    assert S.worth_detail_fetch("Security Engineer", "Austin") is False
    assert S.worth_detail_fetch("Security Engineer", "Bengaluru") is True


def test_end_to_end_with_matcher(site):
    from src.matcher import MatchConfig, Matcher
    m = Matcher(MatchConfig(keywords=["security engineer"], product_keywords=[], max_experience_years=3))
    co = Company(name="X", ats="sitemap", slug="x", sitemap_url="https://careers.x.com/jobs-sitemap.xml",
                 job_url_pattern=r"/jobs/(?P<title>[^/]+)/$")
    kept = [j.title for j in S.fetch(co) if m.evaluate(j)]
    assert kept == ["Security Engineer"]


def test_byte_order_mark_sitemap_parses():
    # Palo Alto's sitemap starts with a UTF-8 BOM; validate run #3 failed with "invalid token: line 1, column 1"
    raw = ("﻿" + URLSET).encode("utf-8")
    assert len(S.parse_sitemap(raw.decode("utf-8"))[0]) == 4
    assert len(S.parse_sitemap(raw.decode("latin-1"))[0]) == 4   # what requests produced without a charset


def test_http_text_decoding_strips_bom_and_defaults_to_utf8():
    from src.http_client import _decode_text

    class R:
        def __init__(self, content, ctype, encoding):
            self.content, self.headers, self.encoding = content, {"Content-Type": ctype}, encoding
    bom = "﻿<urlset/>".encode("utf-8")
    assert _decode_text(R(bom, "application/xml", "ISO-8859-1")) == "<urlset/>"
    assert _decode_text(R("Zürich".encode("utf-8"), "text/html", "ISO-8859-1")) == "Zürich"
    assert _decode_text(R("Zürich".encode("latin-1"), "text/html; charset=ISO-8859-1", "ISO-8859-1")) == "Zürich"


def test_workday_sitemap_pattern(monkeypatch):
    # Workday boards publish https://<host>/<site>/siteMap.xml (no lastmod); URL holds city + title + req id
    base = "https://nvidia.wd5.myworkdayjobs.com/NVIDIAExternalCareerSite/job/"
    xml = ('<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
           f"<url><loc>{base}India-Pune/Security-Engineer---Product-Security_JR2024618</loc></url>"
           f"<url><loc>{base}US-CA-Santa-Clara/Security-Engineer_JR2028241</loc></url>"
           f"<url><loc>{base}India-Bengaluru/Senior-Sales-Manager_JR2027003</loc></url></urlset>")
    opened = []

    def fake(url, **kw):
        if url.endswith("robots.txt"):
            return "User-agent: *\nAllow: /NVIDIAExternalCareerSite/\n"
        if url.endswith("siteMap.xml"):
            return xml
        opened.append(url)
        return "<html><head><title>Security Engineer</title></head><body>0-2 years</body></html>"
    monkeypatch.setattr(S, "get_text", fake)
    monkeypatch.setattr(S, "DEFAULT_DELAY", 0)
    monkeypatch.setattr(S, "_robots", {})
    co = Company(name="NVIDIA", ats="sitemap", slug="nvidia-wdsm",
                 sitemap_url="https://nvidia.wd5.myworkdayjobs.com/NVIDIAExternalCareerSite/siteMap.xml",
                 job_url_pattern=r"/job/(?P<city>[^/]+)/(?P<title>[^/]+)_[^/_]+$")
    jobs = list(S.fetch(co))
    assert len(jobs) == 3 and jobs[0].title == "Security Engineer"          # page title wins once opened
    assert jobs[1].title == "Security Engineer" and "Santa Clara" in jobs[1].location  # from the URL only
    assert opened == [base + "India-Pune/Security-Engineer---Product-Security_JR2024618"]  # US + sales never opened


def test_gone_job_page_does_not_kill_company():
    # CVS 2026-12-09: one job page answered 410 Gone and the whole company FAILED
    import requests
    from unittest import mock
    from src import http_client as H
    resp = mock.Mock(status_code=410, headers={}, content=b"", encoding=None)
    with mock.patch.object(H.requests, "request", return_value=resp), mock.patch.object(H, "_politeness_wait"):
        try:
            H.get_text("https://jobs.example.com/job/1")
            raise AssertionError("expected HttpError")
        except H.HttpError as e:
            assert "410" in str(e) and "(permanent)" in str(e)
        except requests.HTTPError:
            raise AssertionError("raw requests error escaped: would kill the whole company")


def test_slug_to_text_decodes_percent_encoding_before_title_case():
    """L'Oreal (2026-12-23): percent-encoded slugs came out as "%E7%Be%8E..." and never matched."""
    assert S.slug_to_text("%E7%BE%8E%E5%A6%86-security-engineer") == "美妆 Security Engineer"
    assert S.slug_to_text("cyber%20security-analyst") == "Cyber Security Analyst"
    # plain ASCII slugs (NetApp, Synopsys, Palo Alto ...) are unchanged
    assert S.slug_to_text("asic-physical-design-sr-engineer") == "Asic Physical Design Sr Engineer"
    assert S.slug_to_text("senior-solution-consultant-2") == "Senior Solution Consultant"



@pytest.mark.parametrize("country,accepted", [("in", True), (None, False)])
def test_india_only_site_without_job_locations(monkeypatch, country, accepted):
    # D. E. Shaw India: the job page's data names no place (real page, 2026-12-25)
    from src.matcher import location_ok
    url = "https://www.deshawindia.com/careers/network-security-engineer-8649"
    page = (Path(__file__).parent / "fixtures" / "sitemap_deshaw_job.html").read_text("utf-8")
    monkeypatch.setattr(S, "get_text", lambda u, **k: f"<urlset><url><loc>{url}</loc></url></urlset>" if u.endswith(".xml") else page)
    monkeypatch.setattr(S, "_polite_get", lambda u: page)
    job, = S.fetch(Company("D. E. Shaw", "sitemap", "x", country=country, sitemap_url="https://www.deshawindia.com/sitemap.xml",
                                 job_url_pattern=r"/careers/(?P<title>[^/]+)-\d+$"))
    assert job.title == "Network Security Engineer" and location_ok(job)[0] is accepted
    assert "at least 5 years" in job.description                     # from the "skills" field: too senior, no alert
    assert (job.posted_at, job.date_is_posting) == ("", False)      # the page gives the day it was opened, not a date


@pytest.mark.parametrize("name,host,city,title,posted", [
    ("cummins", "cummins.jobs", "pune-ind/cybersecurity-advisor-senior", "Cybersecurity Advisor - Senior", "2026-12-11"),
    ("pearson", "pearson.jobs", "bangalore-ind/senior-specialist-application-security", "Senior Specialist, Application Security", "2026-12-08")])
def test_job_text_from_the_data_file(monkeypatch, name, host, city, title, posted):
    # DirectEmployers ".jobs" sites: the job page itself is an empty shell titled "Jobs"
    from src.matcher import location_ok
    data = (Path(__file__).parent / "fixtures" / f"dejobs_{name}_job.json").read_text("utf-8")
    jid = __import__("json").loads(data)["guid"]
    url, asked = f"https://{host}/{city}/{jid}/job/", []
    monkeypatch.setattr(S, "get_text", lambda u, **k: f"<urlset><url><loc>{url}</loc></url></urlset>")
    monkeypatch.setattr(S, "_polite_get", lambda u: asked.append(u) or data)
    job, = S.fetch(Company(name, "sitemap", name, sitemap_url=f"https://{host}/sitemaps/jobs_1.xml",
                           job_url_pattern=r"/(?P<city>[^/]+)/(?P<title>[^/]+)/(?P<id>[0-9A-F]{32})/job/?$",
                           job_data_url=f"https://microsites.dejobs.org/{name}-jobs/data/{{id}}.json"))
    assert asked == [f"https://microsites.dejobs.org/{name}-jobs/data/{jid}.json"]
    assert (job.title, job.url, job.posted_at, job.date_is_posting) == (title, url, posted, True)
    assert job.location.endswith("India") and location_ok(job)[0] and len(job.description) > 500


@pytest.mark.parametrize("bad", ["not json", "[1, 2]"])
def test_one_broken_data_file_does_not_lose_the_company(monkeypatch, bad):
    urls = [f"https://cummins.jobs/pune-ind/security-analyst/{c * 32}/job/" for c in "AB"]
    good = (Path(__file__).parent / "fixtures" / "dejobs_cummins_job.json").read_text("utf-8")
    monkeypatch.setattr(S, "get_text", lambda u, **k: "<urlset>" + "".join(f"<url><loc>{x}</loc></url>" for x in urls) + "</urlset>")
    monkeypatch.setattr(S, "_polite_get", lambda u: bad if "A" * 32 in u else good)
    kw = dict(sitemap_url="https://cummins.jobs/s.xml", job_data_url="https://microsites.dejobs.org/cummins-jobs/data/{id}.json")
    jobs = list(S.fetch(Company("Cummins", "sitemap", "x", job_url_pattern=r"/(?P<city>[^/]+)/(?P<title>[^/]+)/(?P<id>[0-9A-F]{32})/job/?$", **kw)))
    assert [j.title for j in jobs] == ["Security Analyst", "Cybersecurity Advisor - Senior"]
    with pytest.raises(ValueError, match="id"):
        list(S.fetch(Company("Cummins", "sitemap", "x", job_url_pattern=r"/(?P<title>[^/]+)/[0-9A-F]{32}/job/?$", **kw)))


def test_job_text_pattern_reads_the_page_when_json_ld_is_a_teaser(monkeypatch):
    # Real Dassault Systemes page (trimmed, 2026-12-25): its JSON-LD text is cut after 244 characters, while the page
    # asks for "Experience level: 6 to 7 years" and "5-7 years". Without the page text the job passed as "unspecified".
    from pathlib import Path
    from src.main import load_companies, load_settings
    from src.matcher import Matcher
    root = Path(__file__).resolve().parents[1]
    company = next(c for c in load_companies() if c.name == "Dassault Systemes")     # as the bot loads it
    url = "https://www.3ds.com/careers/jobs/network-security-engineer-551057"
    real = (root / "tests/fixtures/dassault_job.html").read_text("utf-8")
    monkeypatch.setattr(S, "get_text", lambda u, **k: f"<urlset><url><loc>{url}</loc></url></urlset>")
    monkeypatch.setattr(S, "_polite_get", lambda u: real)
    job, = S.fetch(company)
    assert job.location == "Pune, MH, India" and "Overall Industry experience of 5-7 years" in job.description
    assert "game-changer" not in job.description                # the company's own closing text is left out
    assert not Matcher(load_settings(None)[0]).evaluate(job)
    # pattern gone after a site redesign: the teaser is kept, nothing breaks
    monkeypatch.setattr(S, "_polite_get", lambda u: real.replace("key-jobdetails", "x").replace("ds-job-wrapper", "y"))
    job, = S.fetch(company)
    assert job.location == "Pune, MH, India" and 0 < len(job.description) < 300


def test_every_setting_in_the_company_file_reaches_the_reader():
    # load_companies copies the settings one by one: a new one was silently dropped (job_text_pattern, 2026-12-25).
    import yaml
    from pathlib import Path
    from src.main import load_companies
    raw = yaml.safe_load((Path(__file__).resolve().parents[1] / "config/companies.yaml").read_text("utf-8"))["companies"]
    loaded = {c.name: c for c in load_companies()}
    lost = [(c["name"], k) for c in raw if c.get("enabled", True) for k, v in c.items()
            if getattr(loaded[c["name"]], k, None) != v]
    assert not lost
