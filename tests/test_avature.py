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
    assert rows[0]["location"].startswith("Multiple Locations") and "Apply" in rows[0]["location"]
    assert rows[1]["location"].startswith("Bengaluru, Karnataka, India")
    assert rows[3]["title"] == "Security Consultant & Analyst"
    assert rows[3]["url"] == "https://jobs.siemens.com/en_US/careers/JobDetail/Security-Consultant-Infrastructure-Security/134357"


def test_fetch_keeps_india_and_checks_multiple_locations(monkeypatch):
    opened = []

    def fake(url, **kw):
        if "SearchJobs" in url:
            return PAGE1 if "search=security" in url and "folderOffset=0" in url else "<html></html>"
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
            return PAGE1 if "search=security" in url and "folderOffset=0" in url else ""
        return "<p>Locations: Munich, Germany; Bangalore, India</p>"
    monkeypatch.setattr(A, "get_text", fake)
    jobs = list(A.fetch(Company(name="S", ats="avature", slug="s", avature_url=BASE)))
    assert any(j.source_id == "531378" and "India" in j.location for j in jobs)
