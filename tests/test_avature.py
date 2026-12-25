import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.adapters import avature as A  # noqa: E402
from src.models import Company  # noqa: E402

BASE = "https://jobs.siemens.com/en_US/externaljobs/SearchJobs/"
PAGE1 = """
<ul>
 <li><a href="https://jobs.siemens.com/en_US/externaljobs/JobDetail/531378">Senior Solution Architect IT/OT Security Platforms (f/m/d)</a>
     <span>Multiple Locations</span> <a href="/en_US/externaljobs/JobDetail/531378">Apply</a></li>
 <li><a href="https://jobs.siemens.com/en_US/externaljobs/JobDetail/600001">Cyber Security Engineer</a>
     <div class="loc">Bengaluru, Karnataka, India</div></li>
 <li><a href="https://jobs.siemens.com/en_US/externaljobs/JobDetail/523040">Senior Commissioning Technician - Security</a>
     <div>Cypress, California, United States of America</div></li>
 <li><a href="/en_US/careers/JobDetail/Security-Consultant-Infrastructure-Security/134357">Security Consultant &amp; Analyst</a>
     <p>Pune, IN, India</p></li>
</ul>"""


def test_parse_results():
    rows = A.parse_results(PAGE1, BASE)
    assert [r["id"] for r in rows] == ["531378", "600001", "523040", "134357"]
    assert rows[0]["location"].startswith("Multiple Locations")
    assert rows[1]["location"] == "Bengaluru, Karnataka, India"
    assert rows[3]["title"] == "Security Consultant & Analyst"
    assert rows[3]["url"] == "https://jobs.siemens.com/en_US/careers/JobDetail/Security-Consultant-Infrastructure-Security/134357"


def test_fetch_keeps_india_and_checks_multiple_locations(monkeypatch):
    opened = []

    def fake(url, **kw):
        if "SearchJobs" in url:
            return PAGE1 if "search=security+India" in url and "folderOffset=0" in url else "<html></html>"
        opened.append(url)
        if url.endswith("531378"):
            return "<p>Locations: Munich, Germany; Zug, Switzerland</p>"
        return "<p>Location: India. 0-2 years of experience.</p>"
    monkeypatch.setattr(A, "get_text", fake)
    co = Company(name="Siemens", ats="avature", slug="siemens", avature_url=BASE)
    jobs = list(A.fetch(co))
    assert sorted(j.source_id for j in jobs) == ["134357", "600001"]      # US dropped; multi-location w/o India dropped
    assert not any(u.endswith("523040") for u in opened)                 # US job never opened
    assert "0-2 years" in [j for j in jobs if j.source_id == "600001"][0].description


def test_multiple_locations_including_india_is_kept(monkeypatch):
    def fake(url, **kw):
        if "SearchJobs" in url:
            return PAGE1 if "search=security+India" in url and "folderOffset=0" in url else ""
        return "<p>Locations: Munich, Germany; Bangalore, India</p>"
    monkeypatch.setattr(A, "get_text", fake)
    jobs = list(A.fetch(Company(name="S", ats="avature", slug="s", avature_url=BASE)))
    assert any(j.source_id == "531378" and "India" in j.location for j in jobs)


SIEMENS_LIKE = """<article><h3><a class="link" href="https://jobs.siemens.com/en_US/externaljobs/JobDetail/497304">
  Teamlead Engineering Security </a></h3>""" + " " * 3000 + """<span class="list-item-location"> <span class="list-item-jobCity">Pune</span>
  <span class="separator">, </span><span class="list-item-jobState">Maharashtra</span><span class="separator">, </span>
  <span class="list-item-jobCountry">India</span></span> <span class="separator">&nbsp;&#8226;&nbsp;</span>
  <span class="list-item-jobId">Job ID: 497304</span></article>"""


def test_real_layout_long_gap_and_split_location():
    # Siemens 2026-12-09: >1500 chars of blanks between title and location; city/state/country in separate spans
    r = A.parse_results(SIEMENS_LIKE, "https://jobs.siemens.com/en_US/externaljobs/SearchJobs/")[0]
    assert r["location"] == "Pune, Maharashtra, India"


def test_pages_of_6_are_followed(monkeypatch):
    # the site ignores folderRecordsPerPage=50 and returns 6 per page: keep paging by the real size
    offsets = []
    def fake(url, **kw):
        if "SearchJobs" in url:
            from urllib.parse import parse_qs, urlparse
            off = int(parse_qs(urlparse(url).query)["folderOffset"][0])
            offsets.append(off)
            if "search=security+India" in url and off < 12:
                return "".join(f'<a href="/x/JobDetail/{off + i}">Security Analyst {off + i}</a><p>Chennai, India</p>' for i in range(6))
            return ""
        return "<p>0-2 years</p>"
    monkeypatch.setattr(A, "get_text", fake)
    jobs = list(A.fetch(Company(name="S", ats="avature", slug="s", avature_url="https://s.example/SearchJobs/")))
    assert len(jobs) == 12 and 6 in offsets and 12 in offsets


def test_unreadable_layout_is_an_error(monkeypatch):
    import pytest
    from src.http_client import HttpError
    monkeypatch.setattr(A, "get_text", lambda url, **k: "<html>nothing here</html>")
    with pytest.raises(HttpError, match="layout not recognised"):
        list(A.fetch(Company(name="S", ats="avature", slug="s", avature_url="https://s.example/SearchJobs/")))


def test_plain_search_fallback_when_india_search_is_empty(monkeypatch):
    # MetLife 2026-12-09: "security India" -> nothing, plain "security" -> an India job
    def fake(url, **kw):
        if "SearchJobs" in url:
            if "search=security&" in url and "folderOffset=0" in url:
                return '<a href="/ml/JobDetail/Assistant-Manager/21021">Assistant Manager- Security Services</a><p>Noida, India</p>'
            return "<html>0 results</html>"
        return "<p>1-3 years</p>"
    monkeypatch.setattr(A, "get_text", fake)
    jobs = list(A.fetch(Company(name="MetLife", ats="avature", slug="m", avature_url="https://m.example/SearchJobs/")))
    assert [j.source_id for j in jobs] == ["21021"]


def test_jobid_query_links_and_offsets(monkeypatch):
    # Macquarie 2026-12-09: links JobDetail?jobId=24880, paging with jobOffset/jobRecordsPerPage
    page = ('<a href="https://recruitment.macquarie.com/en_US/careers/JobDetail?jobId=24706">Senior Associate | DevOps Engineer</a>'
            '<p>ID 24706 Gurugram Office 06 Nov 2026</p>'
            '<a href="https://recruitment.macquarie.com/en_US/careers/JobDetail?jobId=24960">Security Engineer</a><p>ID 24960 Manila Office</p>')
    rows = A.parse_results(page, "https://recruitment.macquarie.com/en_US/careers/SearchJobs/")
    assert [r["id"] for r in rows] == ["24706", "24960"] and "Gurugram" in rows[0]["location"]
    u = A._search_url(Company(name="M", ats="avature", slug="m", avature_url="https://m/SearchJobs/"), "security", 9)
    assert "jobOffset=9" in u and "folderOffset=9" in u


def test_more_than_thirty_job_pages_are_opened(monkeypatch):
    # Deloitte, 2026-12-26: 29 plausible India jobs with a limit of 30; one more would have passed unread.
    items = "".join(f'<li><a href="/en_US/careers/JobDetail/{600000 + i}">Security Engineer</a><div>Pune, Maharashtra, India</div></li>'
                    for i in range(45))

    def fake(url, **kw):
        if "SearchJobs" in url:
            return f"<ul>{items}</ul>" if "search=security+India" in url and "folderOffset=0" in url else "<html></html>"
        return "<p>8 years of experience</p>"
    monkeypatch.setattr(A, "get_text", fake)
    jobs = list(A.fetch(Company(name="Deloitte", ats="avature", slug="d", avature_url=BASE)))
    assert len(jobs) == 45 and all("8 years" in j.description for j in jobs)
