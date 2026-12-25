import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT))
import detect_systems as D  # noqa: E402


def test_fingerprints():
    html = ('<a href="https://gehc.wd5.myworkdayjobs.com/en-US/GEHC_ExternalSite/job/x">x</a>'
            '<script src="https://cdn.phenompeople.com/x.js"></script>'
            '<a href="https://jpmc.fa.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_1001/jobs">j</a>'
            '<a href="https://jobs.lever.co/acme">l</a>')
    got = {(s, i) for s, i, _ in D.fingerprint(html)}
    assert ("workday", "gehc.wd5.myworkdayjobs.com/GEHC_ExternalSite") in got
    assert ("oracle", "jpmc.fa.oraclecloud.com/CX_1001") in got
    assert ("lever", "acme") in got and any(s == "phenom" for s, _ in got)


def test_follows_job_links_on_same_site(monkeypatch):
    pages = {"https://careers.acme.com/": '<a href="/search-jobs">Jobs</a><a href="https://other.com/jobs">x</a>',
             "https://careers.acme.com/search-jobs": '<a href="https://acme.wd1.myworkdayjobs.com/Ext/job/1">j</a>'}
    monkeypatch.setattr(D, "probe", lambda m, url, **k: pages.get(url))
    r = D.detect("Acme", ["https://careers.acme.com/"])
    assert r["found"][0][:2] == ("workday", "acme.wd1.myworkdayjobs.com/Ext")
    assert "https://other.com/jobs" not in r["opened"]


def test_list_parses():
    todo = D.read_list(ROOT / "config" / "detect_list.txt")
    assert len(todo) >= 5 and all(u.startswith("https://") for _, us in todo for u in us)


def test_phenom_refnum_is_reported():
    html = '<script>window.phApp = window.phApp || {"refNum":"PGBPGNGLOBAL","locale":"en_in"}</script>'
    assert ("phenom", "PGBPGNGLOBAL", "readable (phenom; refNum shown)") in D.fingerprint(html)



def test_comeet_company_is_reported():
    html = '<a href="https://www.comeet.com/jobs/upwind/49.004/junior-cloud-security-validation-engineer/25.A68">Apply</a>'
    assert ("comeet", "upwind/49.004", "readable (comeet)") in D.fingerprint(html)
