"""Avature and SuccessFactors job pages follow robots.txt too (owner rule 2026-12-10):
the ONLY reason not to open a page is that the site's robots.txt exists and forbids it.
Missing or unreachable robots.txt -> the page is opened."""
from src.adapters import avature as A
from src.adapters import successfactors as S
from src.http_client import HttpError
from src.models import Company
from tests.test_avature import BASE, PAGE1
from tests.test_successfactors import VOLVO, page, row

SIEMENS = Company(name="Siemens", ats="avature", slug="siemens", avature_url=BASE)


def _avature(monkeypatch, robots):
    opened = []

    def fake(url, **kw):
        if url.endswith("/robots.txt"):
            if isinstance(robots, Exception):
                raise robots
            return robots
        if "SearchJobs" in url:
            return PAGE1 if "search=security+India" in url and "folderOffset=0" in url else "<html></html>"
        opened.append(url)
        return "<p>Locations: Munich, Germany; Bangalore, India. 0-2 years of experience.</p>"
    monkeypatch.setattr(A, "get_text", fake)
    return opened


def test_avature_forbidden_job_page_is_not_opened(monkeypatch):
    opened = _avature(monkeypatch, "User-agent: *\nDisallow: /en_US/externaljobs/JobDetail/\n")
    jobs = list(A.fetch(SIEMENS))
    assert not any("/externaljobs/JobDetail/" in u for u in opened)
    by_id = {j.source_id: j for j in jobs}
    assert by_id["600001"].description == ""                 # India job still sent, without its page
    # "Multiple Locations" job: without its page we can't see whether India is one of them, so it
    # is dropped, the same as when its page fails to load (documented, not new).
    assert "531378" not in by_id
    # a page in a folder robots.txt doesn't forbid is still opened
    assert any("/careers/JobDetail/" in u for u in opened)


def test_avature_opens_pages_when_robots_txt_unreachable(monkeypatch):
    opened = _avature(monkeypatch, HttpError("Giving up on https://jobs.siemens.com/robots.txt: HTTP 503"))
    jobs = list(A.fetch(SIEMENS))
    assert any(u.endswith("/JobDetail/600001") for u in opened)
    assert any(j.source_id == "531378" for j in jobs)        # page read, India found


def _sf(monkeypatch, robots):
    urls = []

    def fake(url, **k):
        urls.append(url)
        if url.endswith("/robots.txt"):
            if isinstance(robots, Exception):
                raise robots
            return robots
        if "/search/" in url:
            if "q=security" in url and "startrow=0" in url:
                return page([row(1000000 + i, "Cyber Security Engineer", "Pune, MH, IN, 411001") for i in range(3)], 3)
            return page([], 0)
        return "<p>2-3 years of experience</p>"
    monkeypatch.setattr(S, "get_text", fake)
    return urls


def test_successfactors_forbidden_job_page_is_not_opened(monkeypatch):
    urls = _sf(monkeypatch, "User-agent: *\nDisallow: /job/\n")
    jobs = list(S.fetch(VOLVO))
    assert len(jobs) == 3                                      # jobs still sent
    assert all(j.description == "" for j in jobs)
    assert not any("/job/" in u for u in urls if not u.endswith("/robots.txt"))


def test_successfactors_opens_pages_when_robots_txt_missing(monkeypatch):
    urls = _sf(monkeypatch, HttpError("HTTP 404 (permanent) for https://jobs.volvogroup.com/robots.txt"))
    jobs = list(S.fetch(VOLVO))
    assert all("2-3 years" in j.description for j in jobs)
    assert sum("/job/" in u for u in urls) == 3
