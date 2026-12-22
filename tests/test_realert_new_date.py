"""Owner, 2026-12-22: a job already seen alerts again when its posting date changes to a later
real calendar date (same-ID repost). Relative dates ("30+ Days Ago") never trigger it; seen jobs
with no date on record only get their date remembered (no flood on the first run)."""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.dates import absolute_posted  # noqa: E402
from src.models import Company, Job  # noqa: E402
from src.state import SeenStore  # noqa: E402
from tests.test_main_flow import J, TODAY, env  # noqa: E402,F401  (fixture)


def test_absolute_posted_only_real_dates():
    assert absolute_posted("2026-12-20") == date(2026, 12, 20)
    assert absolute_posted("2026-12-20T10:00:00Z") == date(2026, 12, 20)
    assert absolute_posted("Dec 20, 2026") == date(2026, 12, 20)
    assert absolute_posted("20 December 2026") == date(2026, 12, 20)
    for rel in ("Posted Today", "Posted Yesterday", "Posted 3 Days Ago", "Posted 30+ Days Ago", "", None):
        assert absolute_posted(rel) is None, rel


def test_store_reposted(tmp_path):
    s = SeenStore(tmp_path / "s.json")
    s.mark("fp1", date(2026, 12, 1))
    assert not s.reposted("fp1", date(2026, 12, 1))       # same date
    assert not s.reposted("fp1", date(2026, 11, 20))      # older date
    assert not s.reposted("fp1", None)                    # no real date
    assert s.reposted("fp1", date(2026, 12, 20))          # later date
    assert not s.reposted("new", date(2026, 12, 20))      # never seen: that's "new", not "reposted"
    s.mark("fp2")                                         # seen, date unknown
    assert not s.reposted("fp2", date(2026, 12, 20))
    s.save()
    data = json.loads((tmp_path / "s.json").read_text("utf-8"))
    assert data["posted:fp1"] == "2026-12-01" and "posted:fp2" not in data


def test_same_id_repost_with_new_date_alerts_again(env):
    feed, sent, run = env
    feed["jobs"] = [J(1, posted=(TODAY - timedelta(days=3)).isoformat())]
    assert run() == ["Security Engineer"]
    n = len(sent)
    run()                                                  # same date: no alert
    assert len(sent) == n
    # Reposted under the same id with a new date. (Clear the sent log: the separate 30-day
    # same-title-same-city rule in src/dedupe.py would hold it back otherwise.)
    from src import main as M
    M.SENT_LOG.unlink()
    feed["jobs"] = [J(1, posted=TODAY.isoformat())]
    assert run() == ["Security Engineer"] and len(sent) == n + 1
    run()                                                  # remembered: no third alert
    assert len(sent) == n + 1


def test_relative_dates_never_realert(env):
    feed, sent, run = env
    feed["jobs"] = [J(2, posted="Posted 3 Days Ago")]
    run()
    n = len(sent)
    from src import main as M
    M.SENT_LOG.unlink()
    feed["jobs"] = [J(2, posted="Posted Today")]           # looks newer, but it's relative text
    run()
    assert len(sent) == n


def test_seen_job_without_date_on_record_is_not_resent(env):
    """Jobs remembered before this change have no date on record: no flood on the first run."""
    feed, sent, run = env
    from src import main as M
    feed["jobs"] = [J(3, posted=TODAY.isoformat())]
    s = SeenStore(M.STATE_FILE)
    s.mark(feed["jobs"][0].fingerprint)                   # old-style entry: id only
    s.save()
    run()
    assert sent == []
    data = json.loads(M.STATE_FILE.read_text("utf-8"))
    assert data["posted:" + feed["jobs"][0].fingerprint] == TODAY.isoformat()   # remembered now


def test_merge_keeps_latest_posting_date_and_earliest_first_seen(tmp_path):
    from scripts.merge_state import merge_seen
    base, ours, theirs = (tmp_path / n for n in ("b", "o", "t"))
    base.write_text("{}", "utf-8")
    ours.write_text(json.dumps({"fp": "2026-12-01", "posted:fp": "2026-12-01"}), "utf-8")
    theirs.write_text(json.dumps({"fp": "2026-12-05", "posted:fp": "2026-12-20"}), "utf-8")
    out = json.loads(merge_seen(str(base), str(ours), str(theirs)))
    assert out == {"fp": "2026-12-01", "posted:fp": "2026-12-20"}


def test_last_changed_dates_never_realert(env, monkeypatch):
    """Greenhouse updated_at / sitemap <lastmod> (date_is_posting=False) are not posting dates."""
    from src import main as M
    feed, sent, run = env
    day = {"d": TODAY - timedelta(days=3)}

    def fetch(c):
        return [Job(company="Acme", title="Security Engineer", url="https://jobs.example.com/5",
                    location="Pune, India", description="2 years of experience.", source_id="5",
                    posted_at=day["d"].isoformat(), date_is_posting=False)]
    monkeypatch.setattr(M, "fetch_jobs", fetch)
    run()
    n = len(sent)
    M.SENT_LOG.unlink()
    day["d"] = TODAY                                       # page edited: "last changed" moves
    run()
    assert len(sent) == n


def test_old_posting_date_survives_save(tmp_path):
    """Review 2026-12-22: prune() dropped posted: keys by their own (old) date, so a long-open
    job's repost was then recorded silently. They now live as long as their seen id."""
    s = SeenStore(tmp_path / "s.json")
    old = date.today() - timedelta(days=400)
    s.mark("fp", old)
    s.save()
    s2 = SeenStore(tmp_path / "s.json")
    assert s2.posted("fp") == old and s2.reposted("fp", date.today())


def test_posted_key_pruned_with_its_id(tmp_path):
    p = tmp_path / "s.json"
    p.write_text(json.dumps({"fp": "2020-01-01", "posted:fp": "2020-01-01",
                             "keep": date.today().isoformat(), "posted:keep": "2020-01-01"}), "utf-8")
    s = SeenStore(p)
    s.save()
    assert json.loads(p.read_text("utf-8")) == {"keep": date.today().isoformat(), "posted:keep": "2020-01-01"}


def test_readers_mark_last_changed_dates():
    from src.adapters import greenhouse as G
    jobs = {"jobs": [{"id": 1, "title": "Security Engineer", "absolute_url": "u1", "location": {"name": "Pune"},
                      "first_published": "2026-12-01T00:00:00Z", "updated_at": "2026-12-20T00:00:00Z"},
                     {"id": 2, "title": "Security Engineer", "absolute_url": "u2", "location": {"name": "Pune"},
                      "first_published": None, "updated_at": "2026-12-20T00:00:00Z"}]}
    import src.adapters.greenhouse as GM
    orig = GM.get_json
    GM.get_json = lambda *a, **k: jobs
    try:
        got = list(G.fetch(Company(name="X", ats="greenhouse", slug="x")))
    finally:
        GM.get_json = orig
    assert [(j.posted_at, j.date_is_posting) for j in got] == [("2026-12-01", True), ("2026-12-20", False)]


def test_sitemap_lastmod_is_not_a_posting_date_but_page_date_is(monkeypatch):
    from src.adapters import sitemap as S
    xml = ('<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
           '<url><loc>https://c.x/job/bengaluru/security-engineer/1/11</loc><lastmod>2026-12-20</lastmod></url>'
           '<url><loc>https://c.x/job/bengaluru/senior-accountant/1/12</loc><lastmod>2026-12-20</lastmod></url>'
           '</urlset>')
    page = ('<html><head><script type="application/ld+json">{"@type":"JobPosting","title":"Security Engineer",'
            '"datePosted":"2026-12-01"}</script></head><body>x</body></html>')
    monkeypatch.setattr(S, "get_text", lambda url, **kw: "User-agent: *\nCrawl-delay: 0\n" if url.endswith("robots.txt")
                        else xml if url.endswith(".xml") else page)
    monkeypatch.setattr(S, "DEFAULT_DELAY", 0)
    monkeypatch.setattr(S, "_robots", {})
    co = Company(name="X", ats="sitemap", slug="x", sitemap_url="https://c.x/sitemap.xml",
                 job_url_pattern=r"/job/(?P<city>[^/]+)/(?P<title>[^/]+)/1/\d+$")
    got = {j.title: (j.posted_at, j.date_is_posting) for j in S.fetch(co)}
    assert got["Security Engineer"] == ("2026-12-01", True)      # page opened: its datePosted
    assert got["Senior Accountant"] == ("2026-12-20", False)     # not opened: lastmod only
