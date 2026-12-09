import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.adapters import bigtech as B  # noqa: E402
from src.models import Company  # noqa: E402

# same markup as the real Google results page (2026-12-09)
def g_item(i, title, loc):
    return (f"<li class=\"lLd3Je\" ssk='18:{i}'><div><h3 class=\"QJPWVe\">{title}</h3>"
            f"<span class=\"r0wTof \">{loc}</span><p>Minimum qualifications: 2 years of experience in SOC.</p>"
            f"<a href=\"jobs/results/{i}-sec-analyst?location=India\">Learn more</a></div></li>")


def test_google_parse_and_fetch(monkeypatch):
    p1 = "<ul>" + g_item(127939003679679174, "Security Analyst, gTech Risk Solutions", "Hyderabad, Telangana, India") + "</ul>"
    monkeypatch.setattr(B, "get_text", lambda url, **k: p1 if "q=security" in url and "page=" not in url else "<ul></ul>")
    jobs = list(B.fetch_google(Company(name="Google", ats="google", slug="google")))
    assert len(jobs) == 1 and jobs[0].location == "Hyderabad, Telangana, India"
    assert jobs[0].url.endswith("/127939003679679174-sec-analyst") and "2 years of experience" in jobs[0].description


def test_google_layout_change_is_an_error(monkeypatch):
    import pytest
    from src.http_client import HttpError
    monkeypatch.setattr(B, "get_text", lambda url, **k: "<html>new layout</html>")
    with pytest.raises(HttpError, match="layout may have changed"):
        list(B.fetch_google(Company(name="Google", ats="google", slug="google")))


def apple_page(rows, total):   # the real page embeds JSON inside a JS string literal
    data = {"loaderData": {"search": {"searchResults": rows, "totalRecords": total}}}
    return '<script>window.__staticRouterHydrationData = JSON.parse(' + json.dumps(json.dumps(data)) + ');</script>'


def test_apple(monkeypatch):
    rows = [{"positionId": "200696589", "postingTitle": "Security Operations (SecOps) Engineer",
             "locations": [{"name": "Bengaluru"}], "postDateInGMT": "2026-12-02T04:42:03.612Z",
             "transformedPostingTitle": "security-operations-secops-engineer", "jobSummary": "Protect Apple", "homeOffice": False}]
    monkeypatch.setattr(B, "get_text", lambda url, **k: apple_page(rows, 1) if "search=security" in url else apple_page([], 0))
    jobs = list(B.fetch_apple(Company(name="Apple", ats="apple", slug="apple")))
    assert jobs[0].url == "https://jobs.apple.com/en-in/details/200696589/security-operations-secops-engineer"
    assert jobs[0].location == "Bengaluru, India" and jobs[0].posted_at == "2026-12-02"
