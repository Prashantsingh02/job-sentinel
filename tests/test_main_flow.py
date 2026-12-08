"""End-to-end run tests with fake companies (no network, no Telegram).

Covers Phase 2: no repeat alerts across runs, recruiter edits don't re-alert,
Greenhouse location order can't change the ID, --seed, freshness rule.
"""
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import main as M  # noqa: E402
from src.models import Company, Job  # noqa: E402

TODAY = date.today()  # main uses the UTC date; fine for day-granularity tests


def J(i, title="Security Engineer", loc="Pune, India", posted=None, company="Acme"):
    return Job(company=company, title=title, url=f"https://jobs.example.com/{i}?utm=x{i}",
               location=loc, description="2 years of experience.", source_id=str(i),
               posted_at=posted or TODAY.isoformat())


@pytest.fixture
def env(tmp_path, monkeypatch):
    feed = {"jobs": []}
    sent = []
    import shutil
    shutil.copytree(Path(M.ROOT) / "config", tmp_path / "config")
    monkeypatch.setattr(M, "ROOT", tmp_path)
    monkeypatch.setattr(M, "STATE_FILE", tmp_path / "state" / "seen.json")
    monkeypatch.setattr(M, "TRACKER_FILE", tmp_path / "tracker.xlsx")
    monkeypatch.setattr(M, "SENT_LOG", tmp_path / "state" / "sent_log.jsonl")
    monkeypatch.setattr(M, "HEALTH_FILE", tmp_path / "state" / "health.json")
    # Never depend on the real clock: tests opt in to the end-of-day run explicitly.
    monkeypatch.setattr(M.digest, "is_end_of_day_run", lambda *a, **k: feed.get("eod", False))
    monkeypatch.setattr(M, "load_companies", lambda: [Company(name="Acme", ats="greenhouse", slug="acme")])

    def fake_fetch(c):
        if feed.get("fail"):
            raise RuntimeError("HTTP 404 (permanent)")
        return real_fetch(c)
    real_fetch = lambda c: [Job(**{k: getattr(j, k) for k in
                        ("company", "title", "url", "location", "description", "source_id", "posted_at")})
                        for j in feed["jobs"]]
    monkeypatch.setattr(M, "fetch_jobs", fake_fetch)
    monkeypatch.setattr(M, "notify", lambda jobs: sent.append([j.title for j in jobs]) or True)
    import src.notifier as N
    files, texts = [], []

    def fake_excel(path, caption):
        import openpyxl
        ws = openpyxl.load_workbook(path).active
        files.append((caption, [r for r in ws.iter_rows(min_row=2, values_only=True)]))
        return True
    monkeypatch.setattr(N, "send_telegram_excel", fake_excel)
    monkeypatch.setattr(N, "send_telegram_text", lambda t: texts.append(t) or True)
    feed["files"], feed["texts"] = files, texts

    def run(*flags):
        monkeypatch.setattr(sys, "argv", ["main", *flags])
        # Exit code 1 is correct when >50% of companies failed (CI alert).
        assert M.main() == (1 if feed.get("fail") else 0)
        return sent[-1] if sent else []
    return feed, sent, run


def test_same_jobs_never_alert_twice(env):
    feed, sent, run = env
    feed["jobs"] = [J(1), J(2)]
    run()
    assert len(sent) == 1 and len(sent[0]) == 2
    run()
    assert len(sent) == 1  # nothing new on the second run


def test_recruiter_edits_title_location_do_not_realert(env):
    feed, sent, run = env
    feed["jobs"] = [J(1)]
    run()
    feed["jobs"] = [J(1, title="Security Engineer I (Updated)", loc="Bengaluru, India")]
    run()
    assert len(sent) == 1


def test_only_truly_new_job_alerts(env):
    feed, sent, run = env
    feed["jobs"] = [J(1)]
    run()
    feed["jobs"] = [J(1), J(2, title="SOC Analyst")]
    run()
    assert sent[-1] == ["SOC Analyst"]


def test_seed_sends_nothing_then_only_new(env):
    feed, sent, run = env
    feed["jobs"] = [J(1), J(2)]
    run("--seed")
    assert sent == []
    feed["jobs"] = [J(1), J(2), J(3, title="Vulnerability Analyst")]
    run()
    assert sent == [["Vulnerability Analyst"]]


def test_old_posting_remembered_silently_unknown_date_alerted(env):
    feed, sent, run = env
    old = (TODAY - timedelta(days=40)).isoformat()
    feed["jobs"] = [J(1, posted=old),
                    J(2, title="SOC Analyst", posted="Posted 30+ Days Ago"),   # Workday, old -> silent
                    J(3, title="SASE Engineer", posted="Posted 2 Days Ago"),   # Workday, fresh -> alert
                    J(4, title="Vulnerability Analyst", posted="some unknown format")]  # unknown -> alert
    run()
    # Known and > 14 days old -> remembered silently. Fresh or unknown -> alerted
    # (never lose a job because a site's date can't be read).
    assert sorted(sent[0]) == ["SASE Engineer", "Vulnerability Analyst"]
    run()
    assert len(sent) == 1  # the stale ones were remembered, so they never alert later either


def test_fingerprint_ignores_tracking_params_when_no_id():
    a = Job(company="A", title="T", url="https://x.com/job/1?utm=1")
    b = Job(company="A", title="T changed", url="https://X.com/job/1/?utm=2#top")
    assert a.fingerprint == b.fingerprint


def test_greenhouse_location_order_is_stable():
    from src.adapters import greenhouse
    data = {"jobs": [{"id": 9, "title": "Security Engineer", "absolute_url": "u",
                      "location": {"name": "Bengaluru, India"}, "offices": [{"name": "Bangalore"}]}]}
    greenhouse.get_json = lambda *a, **k: data
    locs = {next(iter(greenhouse.fetch(Company(name="G", ats="greenhouse", slug="g")))).location for _ in range(20)}
    assert locs == {"Bengaluru, India, Bangalore"}


def test_daily_digest_contains_jobs_from_all_runs(env, tmp_path):
    feed, sent, run = env
    feed["jobs"] = [J(1)]
    run()
    feed["jobs"] = [J(1), J(2, title="SOC Analyst", loc="Remote - Worldwide")]
    feed["eod"] = True
    run()
    digests = [f for f in feed["files"] if f[0].startswith("📋 Daily digest")]
    assert len(digests) == 1
    caption, rows = digests[0]
    assert "2 job(s)" in caption
    assert [r[2] for r in rows] == ["SOC Analyst", "Security Engineer"]  # remote first
    assert not list((tmp_path / "state").glob("daily_digest_*.xlsx"))      # temp file cleaned up


def test_no_digest_outside_end_of_day(env):
    feed, sent, run = env
    feed["jobs"] = [J(1)]
    run()
    assert not [f for f in feed["files"] if f[0].startswith("📋")]


def test_health_warning_after_three_failures_once_per_day(env):
    feed, sent, run = env
    feed["fail"] = True
    run(); run()
    assert feed["texts"] == []
    run()
    assert len(feed["texts"]) == 1 and "Acme" in feed["texts"][0] and "failed 3 runs" in feed["texts"][0]
    run()
    assert len(feed["texts"]) == 1   # same day: not repeated
