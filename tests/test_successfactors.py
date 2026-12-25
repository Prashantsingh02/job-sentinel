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


FEED = """<?xml version="1.0" encoding="UTF-8" ?><rss version='2.0'><channel>
<item><title><![CDATA[Regional Manager of Security Operations (Pune, MH, IN, 411001)]]></title>
<link>https://careers.te.com/job/Pune-Regional-Manager/1438631800/?feedId=n</link>
<pubDate>Sun, 06 Dec 2026 8:00:00 GMT</pubDate><description><![CDATA[<p>3 years of SOC experience</p>]]></description></item>
<item><title><![CDATA[UK Account manager ADM (SWINDON, UKM, GB, SN3 5JA)]]></title>
<link>https://careers.te.com/job/SWINDON-UK/1449508700/?feedId=n</link><pubDate>Wed, 09 Dec 2026 8:00:00 GMT</pubDate>
<description><![CDATA[x]]></description></item>
<item><title><![CDATA[Head - Priority Sector Lending (Mumbai, IN)]]></title>
<link>https://jobs.standardchartered.com/job/Mumbai-Head/1374416357/?feedId=n</link><pubDate>Wed, 09 Dec 2026 2:00:00 GMT</pubDate>
<description><![CDATA[y]]></description></item></channel></rss>"""


def test_feed_mode_keeps_india_only(monkeypatch):
    monkeypatch.setattr(S, "get_text", lambda url, **k: FEED if "keywords=security" in url else "<rss></rss>")
    te = Company(name="TE", ats="successfactors", slug="te", sf_url="https://careers.te.com", sf_feed_locale="en_US")
    jobs = list(S.fetch(te))
    assert [j.source_id for j in jobs] == ["1438631800", "1374416357"]
    assert jobs[0].url == "https://careers.te.com/job/Pune-Regional-Manager/1438631800/"
    assert jobs[0].posted_at == "2026-12-06" and "3 years of SOC" in jobs[0].description
    assert jobs[1].location == "Mumbai, IN"


def _site(ids_by_term, size, total=True):
    """A site showing `size` jobs a page; past the end it lists unrelated jobs, as jobs.mcdonalds.com does."""
    import re
    urls = []

    def fake(url, **k):
        if "/search/" not in url:
            return "<p>x</p>"
        urls.append(url)
        ids = ids_by_term.get(re.search(r"q=(\w+)", url).group(1), [])
        start = int(re.search(r"startrow=(\d+)", url).group(1))
        shown = [row(i, "Data Clerk", "Hyderabad, IN, 500081") for i in ids[start:start + size]]
        if ids and start >= len(ids):
            shown = [row(9999999, "Unrelated", "Melbourne, AU")]
        html = page(shown, len(ids))
        return html if total else html.replace("Results", "").replace("<b>", "").replace("</b>", "")
    return fake, urls


def test_ten_jobs_a_page(monkeypatch):
    # McDonald's, 2026-12-25: 18 jobs, 10 a page. The reader jumped 25 and never saw the last 8.
    fake, urls = _site({"security": range(1000000, 1000018)}, 10)
    monkeypatch.setattr(S, "get_text", fake)
    assert {j.source_id for j in S.fetch(VOLVO)} == {str(i) for i in range(1000000, 1000018)}
    assert [u for u in urls if "q=security" in u and "startrow=10" in u] and not any("startrow=20" in u for u in urls)


def test_page_of_known_jobs_is_not_the_end(monkeypatch):
    # The second term's first page can hold only jobs seen under the first one; its next page may still be new.
    fake, _ = _site({"security": range(1000000, 1000010), "cyber": range(1000000, 1000015)}, 10)
    monkeypatch.setattr(S, "get_text", fake)
    assert len(list(S.fetch(VOLVO))) == 15


def test_known_jobs_without_a_total(monkeypatch):
    fake, _ = _site({"security": range(1000000, 1000010), "cyber": range(1000000, 1000015)}, 10, total=False)
    monkeypatch.setattr(S, "get_text", fake)
    assert {str(i) for i in range(1000000, 1000015)} <= {j.source_id for j in S.fetch(VOLVO)}


def test_site_that_ignores_startrow_stops(monkeypatch):
    # Guard against needless requests: career.deutsche-boerse.com gives the same page for every startrow.
    same = "".join(row(1000000 + i, "Data Clerk", "Pune, IN") for i in range(10))
    for head in ("", "of <b>500</b>"):
        urls = []
        monkeypatch.setattr(S, "get_text", lambda url, **k: urls.append(url) or f"{head}<table>{same}</table>")
        assert len(list(S.fetch(VOLVO))) == 10
        assert len(urls) == 2 * len(S.TERMS)


def test_every_plausible_job_page_is_opened(monkeypatch):
    # EY, 2026-12-26: 126 security-titled India jobs; only 30 were opened, the rest passed as "unspecified".
    def fake(url, **k):
        if "/search/" not in url:
            return "<p>8 years of experience</p>"
        start = int(url.split("startrow=")[1].split("&")[0])
        ids = range(1000000, 1000126) if "q=security" in url else []
        return page([row(i, "Security Engineer", "Pune, MH, IN") for i in list(ids)[start:start + 25]], len(ids))
    monkeypatch.setattr(S, "get_text", fake)
    jobs = list(S.fetch(VOLVO))
    assert len(jobs) == 126 and all("8 years" in j.description for j in jobs)
