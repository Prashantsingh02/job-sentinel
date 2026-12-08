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
