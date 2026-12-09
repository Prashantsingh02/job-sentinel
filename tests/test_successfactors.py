import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.adapters import successfactors as S  # noqa: E402
from src.models import Company  # noqa: E402

# same markup as the real jobs.volvogroup.com search page (2026-12-09)
def row(i, title, loc):
    return (f'<tr class="data-row"> <td class="colTitle"> <span class="jobTitle hidden-phone">'
            f'<a href="/job/Bangalore-X-562122/{i}/" class="jobTitle-link">{title}</a></span>'
            f'<span class="jobLocation visible-phone"><span class="jobLocation"> {loc} </span></span></td>'
            f'<td class="colLocation"><span class="jobLocation"> {loc} </span></td></tr>')

def page(rows, total):
    return f"<div>Results <b>1 – {len(rows)}</b> of <b>{total}</b></div><table>{''.join(rows)}</table>"

VOLVO = Company(name="Volvo Group", ats="successfactors", slug="volvo", sf_url="https://jobs.volvogroup.com")


def test_parse_rows_real_layout():
    rows = S.parse_rows(page([row(1379083155, "Senior Cybersecurity Analyst (SOC - L3)", "Bangalore, IN, 562122")], 1),
                        "https://jobs.volvogroup.com")
    assert rows == [{"id": "1379083155", "title": "Senior Cybersecurity Analyst (SOC - L3)",
                     "url": "https://jobs.volvogroup.com/job/Bangalore-X-562122/1379083155/", "location": "Bangalore, IN, 562122"}]


def test_fetch_pages_and_details(monkeypatch):
    urls = []
    def fake(url, **k):
        urls.append(url)
        if "/search/" in url:
            if "q=security" in url and "startrow=0" in url:
                return page([row(1000000 + i, "Cyber Security Engineer", "Pune, MH, IN, 411001") for i in range(25)], 30)
            if "q=security" in url and "startrow=25" in url:
                return page([row(2000000 + i, "Security Analyst", "Chennai, TN, IN") for i in range(5)], 30)
            return page([], 0)
        return "<p>2-3 years of experience</p>"
    monkeypatch.setattr(S, "get_text", fake)
    jobs = list(S.fetch(VOLVO))
    assert len(jobs) == 30 and "2-3 years" in jobs[0].description
    assert all("locationsearch=India" in u for u in urls if "/search/" in u)
    assert not any("startrow=50" in u for u in urls)            # stops at the total (30)


def test_layout_not_recognised(monkeypatch):
    import pytest
    from src.http_client import HttpError
    monkeypatch.setattr(S, "get_text", lambda url, **k: "<html>login</html>")
    with pytest.raises(HttpError, match="layout not recognised"):
        list(S.fetch(VOLVO))
