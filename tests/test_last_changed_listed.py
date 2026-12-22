"""Owner, 2026-12-22: jobs whose only date is a "last changed" date (sitemap <lastmod>, Greenhouse
updated_at without first_published) must not come back as new every 30 days just because a page edit
made the date look fresh. They stay remembered while still listed; forgotten 30 days after last listed."""
import json
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.models import Job  # noqa: E402
from src.state import SeenStore  # noqa: E402
from tests.test_main_flow import TODAY, env  # noqa: E402,F401  (fixture)


def _job(posted):
    return Job(company="Acme", title="Security Engineer", url="https://jobs.example.com/9", location="Pune, India",
               description="2 years of experience.", source_id="9", posted_at=posted, date_is_posting=False)


def _set(path, key, days_ago):
    data = json.loads(path.read_text("utf-8"))
    data[key] = (TODAY - timedelta(days=days_ago)).isoformat()
    path.write_text(json.dumps(data), "utf-8")


def test_listed_job_with_edited_page_is_not_sent_again_after_30_days(env, monkeypatch):
    from src import main as M
    feed, sent, run = env
    cur = {"j": _job(TODAY.isoformat())}
    monkeypatch.setattr(M, "fetch_jobs", lambda c: [cur["j"]])
    assert run() == ["Security Engineer"]                     # genuinely new: sent once
    n = len(sent)
    fp = cur["j"].fingerprint
    _set(M.STATE_FILE, fp, 40)                                # first seen 40 days ago ...
    _set(M.STATE_FILE, "listed:" + fp, 1)                     # ... and still listed yesterday
    SeenStore(M.STATE_FILE).save()                            # an end-of-run prune keeps it
    M.SENT_LOG.unlink()
    cur["j"] = _job(TODAY.isoformat())                        # page edited today: "fresh" lastmod
    run()
    assert len(sent) == n


def test_forgotten_30_days_after_last_listed(tmp_path):
    p = tmp_path / "s.json"
    old = (TODAY - timedelta(days=40)).isoformat()
    p.write_text(json.dumps({"a": old, "listed:a": (TODAY - timedelta(days=31)).isoformat(),
                             "b": old, "listed:b": (TODAY - timedelta(days=5)).isoformat()}), "utf-8")
    SeenStore(p).save()
    assert set(json.loads(p.read_text("utf-8"))) == {"b", "listed:b"}


def test_merge_keeps_latest_listed_date(tmp_path):
    from scripts.merge_state import merge_seen
    b, o, t = (tmp_path / n for n in "bot")
    b.write_text("{}", "utf-8")
    o.write_text(json.dumps({"a": "2026-12-01", "listed:a": "2026-12-10"}), "utf-8")
    t.write_text(json.dumps({"a": "2026-12-01", "listed:a": "2026-12-20"}), "utf-8")
    assert json.loads(merge_seen(str(b), str(o), str(t)))["listed:a"] == "2026-12-20"


def test_job_with_no_date_at_all_is_not_kept_remembered(env, monkeypatch):
    """Review 2026-12-22: no-date jobs (sitemap without lastmod, Greenhouse with neither date) are
    sent again about every 30 days (owner: "a few repeats instead of missing some things")."""
    from src import main as M
    feed, sent, run = env
    j = _job("")
    monkeypatch.setattr(M, "fetch_jobs", lambda c: [j])
    run()
    run()
    assert not any(k.startswith("listed:") for k in json.loads(M.STATE_FILE.read_text("utf-8")))
