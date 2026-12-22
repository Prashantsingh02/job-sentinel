"""Takeda and Intuit (Radancy sitemaps, added 2026-12-22): the sitemap lists jobs worldwide
(validate on the PC: 944 / 599). India jobs are picked by the city in each job link. This checks,
with the real registry entries, that only India-city security jobs are opened and kept.
Job links below have the shape of real links seen in web search (2026-12-21); no network."""
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.adapters import sitemap as S  # noqa: E402
from src.matcher import MatchConfig, Matcher  # noqa: E402
from src.models import Company  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SITES = {
    "Takeda": ("jobs.takeda.com", "1113", ["shenzhen", "beijing", "cambridge"]),
    "Intuit": ("jobs.intuit.com", "27595", ["mountain-view", "san-diego", "toronto"]),
}


def entry(name):
    for c in yaml.safe_load((ROOT / "config" / "companies.yaml").read_text("utf-8"))["companies"]:
        if c["name"] == name:
            return Company(name=c["name"], ats=c["ats"], slug=c["slug"], sitemap_url=c["sitemap_url"],
                           job_url_pattern=c["job_url_pattern"])
    raise AssertionError(f"{name} not in companies.yaml")


@pytest.mark.parametrize("name", list(SITES))
def test_only_india_city_jobs_are_opened_and_kept(name, monkeypatch):
    host, org, abroad = SITES[name]
    urls = [f"https://{host}/job/bengaluru/security-engineer/{org}/111",
            f"https://{host}/job/bengaluru/senior-accountant/{org}/112",
            f"https://{host}/category/software-engineering-jobs/{org}/68357/1"]   # not a job link
    urls += [f"https://{host}/job/{c}/security-engineer/{org}/2{i}" for i, c in enumerate(abroad)]
    xml = ('<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
           + "".join(f"<url><loc>{u}</loc></url>" for u in urls) + "</urlset>")
    opened = []

    def fake_get_text(url, **kw):
        if url.endswith("robots.txt"):
            return "User-agent: *\nCrawl-delay: 0\n"
        if url.endswith(".xml"):
            return xml
        opened.append(url)
        return "<html><head><title>Security Engineer</title></head><body>2 years of experience.</body></html>"
    monkeypatch.setattr(S, "get_text", fake_get_text)
    monkeypatch.setattr(S, "DEFAULT_DELAY", 0)
    monkeypatch.setattr(S, "_robots", {})

    co = entry(name)
    jobs = list(S.fetch(co))
    assert len(jobs) == 2 + len(abroad)                       # category page is not a job
    assert opened == [urls[0]]                                # only the India security job page
    m = Matcher(MatchConfig(keywords=["security engineer"], product_keywords=[], max_experience_years=3))
    kept = [(j.location, j.title) for j in jobs if m.evaluate(j)]
    assert kept == [("Bengaluru", "Security Engineer")]       # abroad jobs dropped by location
