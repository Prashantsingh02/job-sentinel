"""End-to-end run tests with fake companies (no network, no Telegram).

Covers Phase 2: no repeat alerts across runs, recruiter edits don't re-alert,
Greenhouse location order can't change the ID, --seed, freshness rule.
"""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import main as M  # noqa: E402
from src.main import _digest_day as REAL_DIGEST_DAY  # noqa: E402
from src.models import Company, Job  # noqa: E402

TODAY = datetime.now(timezone.utc).date()  # same clock as main.py (UTC), REVIEW-002 #11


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
    monkeypatch.setattr(M, "DIGEST_MARK", tmp_path / "state" / "last_digest.txt")
    # Never depend on the real clock: tests opt in to the end-of-day run explicitly.
    monkeypatch.setattr(M.digest, "is_end_of_day_run", lambda *a, **k: feed.get("eod", False))
    # Tests run at any hour: the digest covers "today in IST" (the day record_sent uses).
    monkeypatch.setattr(M, "_digest_day", lambda now: now.astimezone(M.IST).date())
    monkeypatch.setattr(M, "load_companies", lambda: [Company(name="Acme", ats="greenhouse", slug="acme")])

    def fake_fetch(c):
        if feed.get("fail"):
            raise RuntimeError("HTTP 404 (permanent)")
        return real_fetch(c)
    real_fetch = lambda c: [Job(**{k: getattr(j, k) for k in
                        ("company", "title", "url", "location", "description", "source_id", "posted_at")})
                        for j in feed["jobs"]]
    monkeypatch.setattr(M, "fetch_jobs", fake_fetch)
    def fake_notify(jobs):
        if feed.get("tg_down"):
            return False
        sent.append([j.title for j in jobs])
        return True
    monkeypatch.setattr(M, "notify", fake_notify)
    import src.notifier as N
    files, texts = [], []

    def fake_excel(path, caption):
        feed.setdefault("excel_attempts", []).append(caption)
        if feed.get("tg_down"):
            return False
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
    # Two different roles. (Changed 2026-12 (Rajat): two postings with the same company + title
    # are now sent once, as one role; see src/dedupe.py and tests/test_regressions.py.)
    feed["jobs"] = [J(1), J(2, title="SOC Analyst")]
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


def test_greenhouse_location_order_is_stable(monkeypatch):
    from src.adapters import greenhouse
    data = {"jobs": [{"id": 9, "title": "Security Engineer", "absolute_url": "u",
                      "location": {"name": "Bengaluru, India"}, "offices": [{"name": "Bangalore"}]}]}
    monkeypatch.setattr(greenhouse, "get_json", lambda *a, **k: data)   # REVIEW-002 #10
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


# ---------------- REVIEW-002 (Gemini) fixes ----------------
def test_g1_broken_tracker_does_not_block_alerts(env, tmp_path):
    feed, sent, run = env
    (tmp_path / "tracker.xlsx").write_bytes(b"not a real xlsx")
    feed["jobs"] = [J(1)]
    run()
    assert sent == [["Security Engineer"]]
    run()
    assert len(sent) == 1          # still remembered as seen


def test_g2_greenhouse_null_title_does_not_drop_company(monkeypatch):
    from src.adapters import greenhouse
    data = {"jobs": [{"id": 1, "title": None, "absolute_url": "u1", "location": {"name": "Pune"}},
                     {"id": 2, "title": "SOC Analyst", "absolute_url": "u2", "location": {"name": "Pune"}}]}
    monkeypatch.setattr(greenhouse, "get_json", lambda *a, **k: data)
    jobs = list(greenhouse.fetch(Company(name="G", ats="greenhouse", slug="g")))
    assert [j.title for j in jobs] == ["", "SOC Analyst"]


def test_g3_malformed_seen_entry_does_not_crash_save(tmp_path):
    from src.state import SeenStore
    p = tmp_path / "seen.json"
    p.write_text('{"a": null, "b": "2026-12-01", "c": 5}', encoding="utf-8")
    s = SeenStore(p)
    s.mark("d")
    s.save()
    import json
    data = json.loads(p.read_text(encoding="utf-8"))
    assert "a" not in data and "c" not in data and "d" in data


def test_g6_g8_telegram_down_nothing_marked_no_excel_then_retry(env):
    feed, sent, run = env
    feed["jobs"] = [J(1)]
    feed["tg_down"] = True
    run()
    assert sent == [] and feed["files"] == [] and feed.get("excel_attempts", []) == []  # #8: no Excel either
    feed["tg_down"] = False
    run()
    assert sent == [["Security Engineer"]]      # retried, sent once
    run()
    assert len(sent) == 1


def test_g12_cap_defers_rest_to_next_run(env, tmp_path):
    feed, sent, run = env
    s = (tmp_path / "config" / "settings.yaml").read_text(encoding="utf-8")
    (tmp_path / "config" / "settings.yaml").write_text(s.replace("max_jobs_per_run: 60", "max_jobs_per_run: 2"),
                                                       encoding="utf-8")
    feed["jobs"] = [J(i, title=f"Security Engineer {i}") for i in range(1, 6)]
    run(); run(); run(); run()
    flat = [t for batch in sent for t in batch]
    assert len(flat) == 5 and len(set(flat)) == 5 and [len(b) for b in sent] == [2, 2, 1]


def test_g5_near_stale_jobs_go_first_under_cap(env, tmp_path):
    feed, sent, run = env
    s = (tmp_path / "config" / "settings.yaml").read_text(encoding="utf-8")
    (tmp_path / "config" / "settings.yaml").write_text(s.replace("max_jobs_per_run: 60", "max_jobs_per_run: 1"),
                                                       encoding="utf-8")
    old14 = (TODAY - timedelta(days=14)).isoformat()
    feed["jobs"] = [J(1, title="ZIA ZPA Security Engineer"),            # higher score, fresh
                    J(2, title="Security Engineer", posted=old14)]        # lower score, about to go stale
    run()
    assert sent == [["Security Engineer"]]


def test_g7_digest_once_per_day_and_late_run_covers_yesterday(env, monkeypatch):
    feed, sent, run = env
    feed["jobs"] = [J(1)]
    feed["eod"] = True
    run(); run()                               # second run inside the window (e.g. a manual run)
    assert len([f for f in feed["files"] if f[0].startswith("📋")]) == 1
    from datetime import datetime as DT
    late = DT(2026, 12, 9, 19, 0, tzinfo=timezone.utc)   # = 00:30 IST on Dec 10
    assert REAL_DIGEST_DAY(late).isoformat() == "2026-12-09"
    early = DT(2026, 12, 9, 16, 40, tzinfo=timezone.utc)  # = 22:10 IST on Dec 9
    assert REAL_DIGEST_DAY(early).isoformat() == "2026-12-09"


def test_g4_failed_digest_upload_is_retried(env):
    feed, sent, run = env
    feed["jobs"] = [J(1)]
    run()                                      # job sent normally
    feed["eod"] = True
    feed["tg_down"] = True
    run()                                      # digest upload fails -> not marked as sent
    feed["tg_down"] = False
    run()
    assert len([f for f in feed["files"] if f[0].startswith("📋")]) == 1


def test_pc_recovery_keeps_old_window(env, monkeypatch, tmp_path):
    from src.adapters import workday
    feed, sent, run = env
    mark = tmp_path / "state" / "last_pc_run.txt"
    mark.parent.mkdir()
    previous = (TODAY - timedelta(days=3)).isoformat()
    mark.write_text(previous, encoding="utf-8")
    monkeypatch.setattr(M, "PC_MARK", mark)
    # already had its first look, so only the kept window can bring the job back
    (mark.parent / "pc_first_look.json").write_text('{"companies": ["Acme"]}', encoding="utf-8")
    monkeypatch.setattr(M, "load_companies",
                        lambda: [Company(name="Acme", ats="greenhouse", slug="acme", runner="pc")])
    monkeypatch.setattr(workday, "configure_for_pc", lambda: None)
    monkeypatch.setattr(workday, "POSTED_SINCE", None)
    feed["fail"] = True
    run("--where", "pc")
    feed["fail"] = False
    feed["jobs"] = [J(1, posted=(TODAY - timedelta(days=3)).isoformat())]
    run("--where", "pc")
    assert sent == [["Security Engineer"]]


# ---- first look at a PC company (owner, 2026-12-25: "Add 14-day catch-up") ----

@pytest.fixture
def pc_env(env, monkeypatch, tmp_path):
    from src.adapters import workday
    feed, sent, run = env
    mark = tmp_path / "state" / "last_pc_run.txt"
    mark.parent.mkdir(exist_ok=True)
    mark.write_text(TODAY.isoformat(), encoding="utf-8")          # normal window: since yesterday
    monkeypatch.setattr(M, "PC_MARK", mark)
    monkeypatch.setattr(M, "load_companies",
                        lambda: [Company(name="Acme", ats="greenhouse", slug="acme", runner="pc")])
    monkeypatch.setattr(workday, "configure_for_pc", lambda: None)
    monkeypatch.setattr(workday, "POSTED_SINCE", None)
    monkeypatch.setattr(workday, "POSTED_SINCE_FOR", {})
    return feed, sent, lambda *f: run("--where", "pc", *f), mark.parent / "pc_first_look.json"


def _ago(n):
    return (TODAY - timedelta(days=n)).isoformat()


def test_first_look_covers_14_days_once(pc_env):
    from src.adapters import workday
    feed, sent, run, looked = pc_env
    feed["jobs"] = [J(1, posted=_ago(10)), J(2, title="SOC Analyst", posted=_ago(20))]
    run()
    assert sent == [["Security Engineer"]]                         # 10 days old: sent; 20 days: not
    assert workday.POSTED_SINCE_FOR == {"Acme": TODAY - timedelta(days=14)}
    assert json.loads(looked.read_text("utf-8")) == {"companies": ["Acme"]}
    feed["jobs"].append(J(3, title="Network Security Engineer", posted=_ago(10)))
    run()
    assert len(sent) == 1 and workday.POSTED_SINCE_FOR == {}       # back to the normal window


def test_first_look_repeats_until_the_company_is_read_and_delivered(pc_env):
    feed, sent, run, looked = pc_env
    feed["fail"] = True
    run()
    assert json.loads(looked.read_text("utf-8")) == {"companies": []}
    feed["fail"] = False
    feed["jobs"] = [J(1, posted=_ago(10))]
    run("--dry-run")
    assert json.loads(looked.read_text("utf-8")) == {"companies": []}      # a dry run records nothing
    feed["tg_down"] = True
    run()
    assert json.loads(looked.read_text("utf-8")) == {"companies": []}
    feed["tg_down"] = False
    run()
    assert sent[-1] == ["Security Engineer"] and json.loads(looked.read_text("utf-8")) == {"companies": ["Acme"]}


def test_first_look_waits_for_jobs_over_the_cap(pc_env, monkeypatch):
    feed, sent, run, looked = pc_env
    cfg = M.load_settings(None)[0]
    monkeypatch.setattr(M, "load_settings", lambda p: (cfg, 1))
    feed["jobs"] = [J(1, posted=_ago(10)), J(2, title="SOC Analyst", posted=_ago(9))]
    run()
    assert len(sent) == 1 and json.loads(looked.read_text("utf-8")) == {"companies": []}
    run()
    assert sorted(sent) == [["SOC Analyst"], ["Security Engineer"]]
    assert json.loads(looked.read_text("utf-8")) == {"companies": ["Acme"]}


def test_company_added_later_gets_its_own_first_look(pc_env, monkeypatch):
    from src.adapters import workday
    feed, sent, run, looked = pc_env
    looked.write_text('{"companies": ["Acme", "Gone Inc"]}', encoding="utf-8")
    monkeypatch.setattr(M, "load_companies", lambda: [Company(name=n, ats="greenhouse", slug=n, runner="pc")
                                                      for n in ("Acme", "Newco")])
    run()
    assert workday.POSTED_SINCE_FOR == {"Newco": TODAY - timedelta(days=14)}
    # a company taken off the list is forgotten: added again later, it gets a new first look
    assert json.loads(looked.read_text("utf-8")) == {"companies": ["Acme", "Newco"]}


def test_damaged_first_look_file_means_look_again(pc_env):
    feed, sent, run, looked = pc_env
    for bad in ("", "[]", '{"companies": 5}'):
        looked.write_text(bad, encoding="utf-8")
        assert M.load_first_look() == set()


def test_pc_batch_file_saves_the_first_look_record():
    bat = (Path(M.__file__).resolve().parents[1] / "scripts/pc/run_on_pc.bat").read_text("utf-8")
    assert "state\\pc_first_look.json" in bat
