"""Regression tests for the bugs fixed on branch fix/state-merge-matcher-telegram.

Each test failed on the code before the fix and passes after it. Grouped by area:
state merging between the PC and GitHub runs, experience filter, location filter,
company exclusion, Telegram delivery, main-flow bookkeeping, dashboard, tracker,
HTTP client.
"""
import json
import re
import shutil
import subprocess
import sys
import threading
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import http_client as H  # noqa: E402
from src import main as MAIN  # noqa: E402
from src import matcher as M  # noqa: E402
from src import notifier as N  # noqa: E402
from src import report, tracker  # noqa: E402
from src.models import Job  # noqa: E402
from tests.test_main_flow import J as FlowJob, env  # noqa: E402,F401 — reuse the end-to-end fixture


def J(title="Security Engineer", location="Bengaluru, India", description="", company="Acme", **kw):
    return Job(company=company, title=title, url=kw.pop("url", "https://x.test/job/1"),
               location=location, description=description, source_id=kw.pop("source_id", "1"), **kw)


def exp(desc, title="Security Engineer", company="Acme", max_years=3):
    return M.experience_check(J(title=title, company=company, description=M.clean_text(desc)), max_years)


# =============================================================== state merge ===
GIT = shutil.which("git")
needs_git = pytest.mark.skipif(GIT is None, reason="git not installed")


def _git(cwd, *args, check=True):
    return subprocess.run(["git", *args], cwd=cwd, check=check, capture_output=True, text=True)


def _clone(origin, dest, driver=True):
    _git(origin.parent, "clone", "-q", str(origin), str(dest))
    _git(dest, "config", "user.email", "t@t")
    _git(dest, "config", "user.name", "t")
    if driver:
        _git(dest, "config", "merge.jobsentinel-state.driver",
             f'"{sys.executable}" "{ROOT / "scripts" / "merge_state.py"}" %O %A %B %P')
    return dest


@pytest.fixture
def two_runners(tmp_path):
    """A bare 'GitHub' repo and two clones: the PC runner and the GitHub runner."""
    origin = tmp_path / "origin.git"
    _git(tmp_path, "init", "-q", "--bare", "-b", "main", str(origin))
    seed = _clone(origin, tmp_path / "seed")
    shutil.copy(ROOT / ".gitattributes", seed / ".gitattributes")
    (seed / "state").mkdir()
    (seed / "state" / "seen_jobs.json").write_text(json.dumps({"base1": "2026-12-01"}, indent=0), "utf-8")
    (seed / "state" / "sent_log.jsonl").write_text('{"job_id": "base1", "sent_date": "2026-12-01"}\n', "utf-8")
    tracker.update_tracker(seed / "tracker.xlsx", [J(source_id="base")])
    _git(seed, "add", "-A")
    _git(seed, "commit", "-qm", "base")
    _git(seed, "push", "-q", "origin", "HEAD:main")
    return origin, _clone(origin, tmp_path / "pc"), _clone(origin, tmp_path / "gh")


def _bot_save(clone, seen_add, log_line, job):
    seen = json.loads((clone / "state" / "seen_jobs.json").read_text("utf-8"))
    seen.update(seen_add)
    (clone / "state" / "seen_jobs.json").write_text(json.dumps(seen, indent=0, sort_keys=True), "utf-8")
    with (clone / "state" / "sent_log.jsonl").open("a", encoding="utf-8") as f:
        f.write(log_line + "\n")
    tracker.update_tracker(clone / "tracker.xlsx", [job])
    _git(clone, "add", "-A")
    _git(clone, "commit", "-qm", "bot state")


def _push_like_the_bot(clone):
    """The exact commands the workflow and run_on_pc.bat use."""
    _git(clone, "pull", "-q", "--rebase", "-X", "theirs", "--autostash", "origin", "main")
    _git(clone, "push", "-q", "origin", "HEAD:main")


@needs_git
def test_pc_and_github_saves_keep_both_sides(two_runners):
    origin, pc, gh = two_runners
    _bot_save(pc, {"pc1": "2026-12-09"}, '{"job_id": "pc1", "sent_date": "2026-12-09"}',
              J(title="PC job", source_id="pc1"))
    _bot_save(gh, {"gh1": "2026-12-09"}, '{"job_id": "gh1", "sent_date": "2026-12-09"}',
              J(title="GitHub job", source_id="gh1"))
    _push_like_the_bot(pc)
    _push_like_the_bot(gh)          # GitHub saves second: before the fix this dropped the PC's work

    seen = json.loads((gh / "state" / "seen_jobs.json").read_text("utf-8"))
    assert {"base1", "pc1", "gh1"} <= set(seen), seen
    log_ids = [json.loads(ln)["job_id"] for ln in (gh / "state" / "sent_log.jsonl").read_text("utf-8").splitlines()]
    assert sorted(log_ids) == ["base1", "gh1", "pc1"], log_ids
    titles = {r["Position"] for r in tracker._read_existing(gh / "tracker.xlsx")}
    assert {"PC job", "GitHub job", "Security Engineer"} <= titles, titles


@needs_git
def test_without_driver_config_old_behaviour_loses_data(two_runners, tmp_path):
    """Documents WHY the driver exists: plain -X theirs drops the other runner's log line."""
    origin, pc, _ = two_runners
    gh = _clone(origin, tmp_path / "gh_nodriver", driver=False)
    _bot_save(pc, {"pc1": "2026-12-09"}, '{"job_id": "pc1", "sent_date": "2026-12-09"}', J(source_id="pc1"))
    _bot_save(gh, {"gh1": "2026-12-09"}, '{"job_id": "gh1", "sent_date": "2026-12-09"}', J(source_id="gh1"))
    _push_like_the_bot(pc)
    _push_like_the_bot(gh)
    log_text = (gh / "state" / "sent_log.jsonl").read_text("utf-8")
    assert "pc1" not in log_text   # data loss, as found in the audit


@needs_git
def test_pruned_entries_stay_pruned_after_merge(two_runners):
    origin, pc, gh = two_runners
    # PC prunes base1 (old) and adds pc1; GitHub only adds gh1.
    (pc / "state" / "seen_jobs.json").write_text(json.dumps({"pc1": "2026-12-09"}, indent=0), "utf-8")
    _git(pc, "commit", "-qam", "prune")
    _push_like_the_bot(pc)
    seen = json.loads((gh / "state" / "seen_jobs.json").read_text("utf-8"))
    seen["gh1"] = "2026-12-09"
    (gh / "state" / "seen_jobs.json").write_text(json.dumps(seen, indent=0, sort_keys=True), "utf-8")
    _git(gh, "commit", "-qam", "add")
    _push_like_the_bot(gh)
    merged = json.loads((gh / "state" / "seen_jobs.json").read_text("utf-8"))
    assert set(merged) == {"pc1", "gh1"}, merged


def test_merge_seen_keeps_earliest_date_and_survives_one_broken_side(tmp_path):
    from scripts.merge_state import merge_seen
    o, a, b = tmp_path / "o", tmp_path / "a", tmp_path / "b"
    o.write_text("{}"), a.write_text('{"x": "2026-12-05"}'), b.write_text('{"x": "2026-12-01", "y": "2026-12-02"}')
    assert json.loads(merge_seen(o, a, b)) == {"x": "2026-12-01", "y": "2026-12-02"}
    b.write_text("{not json")
    assert json.loads(merge_seen(o, a, b)) == {"x": "2026-12-05"}


def test_merge_driver_unknown_file_reports_conflict(tmp_path):
    from scripts.merge_state import main as driver
    for n in "oab":
        (tmp_path / n).write_text("x")
    assert driver(["m", str(tmp_path / "o"), str(tmp_path / "a"), str(tmp_path / "b"), "README.md"]) == 1


def test_gitattributes_routes_state_files_to_driver():
    attrs = (ROOT / ".gitattributes").read_text("utf-8")
    for f in ("state/seen_jobs.json", "state/sent_log.jsonl", "tracker.xlsx"):
        assert re.search(rf"^{re.escape(f)}\s+merge=jobsentinel-state$", attrs, re.M), f
    wf = (ROOT / ".github" / "workflows" / "scrape.yml").read_text("utf-8")
    bat = (ROOT / "scripts" / "pc" / "run_on_pc.bat").read_text("utf-8")
    assert "merge.jobsentinel-state.driver" in wf and "merge.jobsentinel-state.driver" in bat


# ================================================================ experience ===
class TestExperience:
    def test_company_boilerplate_is_not_a_requirement(self):
        ok, note = exp("With over 20 years of experience in cybersecurity, Acme is a leader. "
                       "Requirements: 2+ years of experience in SOC operations.")
        assert ok, note

    @pytest.mark.parametrize("sentence", [
        "We have more than 25 years of experience protecting enterprises.",
        "Our company brings over 30 years of experience in network security.",
        "Founded in 1995, with 30 years of experience serving clients worldwide.",
    ])
    def test_more_company_boilerplate(self, sentence):
        ok, note = exp(sentence + " You have 1-2 years of experience with firewalls.")
        assert ok and note == "min 1 yrs", note

    def test_company_voice_with_candidate_words_still_counts(self):
        ok, note = exp("We are looking for someone with 6+ years of experience in security.")
        assert not ok, note

    def test_requirement_bullet_without_the_word_experience(self):
        ok, note = exp("<h3>Requirements</h3><ul><li>7+ years in a security engineering role</li>"
                       "<li>Strong Python</li></ul>")
        assert not ok, note

    def test_preferred_section_bullets_ignored(self):
        ok, note = exp("<h3>Minimum Qualifications</h3><ul><li>2+ years in security operations</li></ul>"
                       "<h3>Preferred Qualifications</h3><ul><li>8+ years in incident response</li></ul>")
        assert ok and note == "min 2 yrs", note

    def test_responsibilities_section_ends_requirements_section(self):
        ok, note = exp("<h3>Requirements</h3><ul><li>2+ years of experience</li></ul>"
                       "<h3>Responsibilities</h3><ul><li>Support 10 years of legacy logs</li></ul>")
        assert ok, note

    def test_range_with_trailing_plus(self):
        ok, note = exp("Requirements: 3-5+ years of experience in security.")
        assert ok and note == "min 3 yrs", note

    def test_years_of_experience_colon_form(self):
        assert not exp("Years of experience: 8. Must have strong networking skills.")[0]
        assert exp("Years of relevant experience - 2")[0]

    @pytest.mark.parametrize("desc,ok_expected", [
        ("Minimum of seven years of experience in network security.", False),
        ("Requires five (5) years of experience in a SOC.", False),
        ("Requires (5) years of experience in a SOC.", False),
        ("At least two years of experience with SIEM tools.", True),
    ])
    def test_spelled_out_numbers(self, desc, ok_expected):
        ok, note = exp(desc)
        assert ok is ok_expected, note

    @pytest.mark.parametrize("desc,ok_expected", [   # behaviour that must NOT change
        ("Requirements: 2+ years of experience in security.", True),
        ("Requirements: 5+ years of experience in security.", False),
        ("5-7 years of experience required.", False),
        ("0-2 years of experience.", True),
        ("Requires 6+ years of experience, ideally with ZIA.", False),
        ("7+ years preferred. 2 years of experience required.", True),
        ("No experience info here.", True),
    ])
    def test_existing_behaviour_kept(self, desc, ok_expected):
        assert exp(desc)[0] is ok_expected


# ================================================================== location ===
class TestLocation:
    @pytest.mark.parametrize("title", ["Distributed Systems Security Engineer",
                                       "Virtualization Security Engineer", "Virtual Desktop Security Analyst"])
    def test_tech_words_in_title_are_not_remote(self, title):
        ok, note = M.location_ok(J(title=title, location=""))
        assert not ok, note

    def test_remote_words_in_location_still_work(self):
        assert M.location_ok(J(location="Virtual"))[0]
        assert M.location_ok(J(location="Distributed"))[0]
        assert M.location_ok(J(title="Security Engineer (Remote)", location=""))[0]

    @pytest.mark.parametrize("loc", ["Remote - APAC (excluding India)", "Remote, Asia except India",
                                     "Remote (outside of India)", "Remote - non-India"])
    def test_india_excluded(self, loc):
        ok, note = M.location_ok(J(location=loc))
        assert not ok, note

    @pytest.mark.parametrize("loc,ok_expected", [
        ("Pune, India", True), ("Remote - US", False), ("New York, NY", False),
        ("Remote - Worldwide", True), ("Hybrid - Bengaluru", True), ("Remote", True),
        ("Remote - EMEA", False), ("Indianapolis, IN", False),
    ])
    def test_existing_behaviour_kept(self, loc, ok_expected):
        assert M.location_ok(J(location=loc))[0] is ok_expected


# ========================================================= company exclusion ===
class TestExclusion:
    def _m(self, *names):
        return M.Matcher(M.MatchConfig(keywords=["security engineer"], exclude_companies=list(names)))

    def test_short_name_does_not_hide_other_companies(self):
        assert self._m("Arm").rejection_reason(J(company="Armis")) == ""

    @pytest.mark.parametrize("company", ["Zscaler", "zscaler", "Zscaler Inc.", "Zscaler (India)"])
    def test_excluded_company_variants_still_excluded(self, company):
        assert self._m("Zscaler").rejection_reason(J(company=company)) == "excluded company"


# ================================================================== telegram ===
class FakeResp:
    def __init__(self, code, body=None):
        self.status_code, self._body = code, body or {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self):
        return self._body


@pytest.fixture
def tg(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "t")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "1")
    monkeypatch.delenv("SMTP_HOST", raising=False)
    monkeypatch.delenv("EMAIL_MODE", raising=False)
    monkeypatch.setattr(N.time, "sleep", lambda s: None)
    calls = []

    def install(responder):
        def post(url, json=None, timeout=None):
            calls.append(json)
            return responder(len(calls), json)
        monkeypatch.setattr(N.requests, "post", post)
    return calls, install


def _many_jobs(n):
    return [J(title=f"Security Engineer {i} " + "x" * 250, source_id=str(i)) for i in range(n)]


class TestTelegram:
    def test_partial_failure_returns_only_delivered_jobs(self, tg):
        calls, install = tg
        install(lambda n, body: FakeResp(200 if n == 1 else 500))
        jobs = _many_jobs(30)
        chunks = N.chunk_messages_indexed("h", [N.format_job_html(j) for j in jobs])
        assert len(chunks) >= 2
        got = N.notify(jobs)
        assert [j.source_id for j in got] == [jobs[i].source_id for i in chunks[0][1]]

    def test_every_job_is_in_exactly_one_chunk(self):
        jobs = _many_jobs(40)
        idx = [i for _, ids in N.chunk_messages_indexed("h", [N.format_job_html(j) for j in jobs]) for i in ids]
        assert idx == list(range(40))

    def test_html_rejected_is_resent_as_plain_text(self, tg):
        calls, install = tg
        install(lambda n, body: FakeResp(400 if body.get("parse_mode") == "HTML" else 200))
        got = N.notify([J()])
        assert len(got) == 1
        assert "parse_mode" not in calls[-1] and "<a href" not in calls[-1]["text"]

    def test_429_waits_then_retries(self, tg):
        calls, install = tg
        install(lambda n, body: FakeResp(429, {"parameters": {"retry_after": 1}}) if n == 1 else FakeResp(200))
        assert len(N.notify([J()])) == 1 and len(calls) == 2

    def test_second_chat_failing_still_counts_as_delivered(self, tg, monkeypatch):
        calls, install = tg
        monkeypatch.setenv("TELEGRAM_CHAT_ID", "1,2")
        install(lambda n, body: FakeResp(200 if body["chat_id"] == "1" else 403))
        assert len(N.notify([J()])) == 1

    def test_quote_in_url_is_escaped(self):
        html_ = N.format_job_html(J(url='https://x.test/job?q="a"'))
        assert '<a href="https://x.test/job?q=&quot;a&quot;">' in html_

    def test_huge_title_never_cuts_inside_a_tag(self):
        j = J(title="T" * 5000, url="https://x.test/" + "a" * 50, location="L" * 5000)
        for m in N.chunk_messages("hdr", [N.format_job_html(j)]):
            assert m.count("<a ") == m.count("</a>") and len(m) <= N.TG_LIMIT

    def test_email_is_fallback_only(self, tg, monkeypatch):
        calls, install = tg
        install(lambda n, body: FakeResp(200))
        sent = []
        monkeypatch.setattr(N, "send_email", lambda jobs: sent.append(jobs) or True)
        N.notify([J()])
        assert sent == []

    def test_email_carries_only_jobs_telegram_missed(self, tg, monkeypatch):
        calls, install = tg
        install(lambda n, body: FakeResp(200 if n == 1 else 500))
        sent = []
        monkeypatch.setattr(N, "send_email", lambda jobs: sent.append(jobs) or True)
        jobs = _many_jobs(30)
        got = N.notify(jobs)
        assert len(got) == 30 and 0 < len(sent[0]) < 30

    def test_email_mode_always(self, tg, monkeypatch):
        calls, install = tg
        install(lambda n, body: FakeResp(200))
        monkeypatch.setenv("EMAIL_MODE", "always")
        sent = []
        monkeypatch.setattr(N, "send_email", lambda jobs: sent.append(jobs) or True)
        N.notify([J()])
        assert len(sent) == 1

    def test_not_configured_delivers_nothing(self, monkeypatch):
        monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
        monkeypatch.delenv("SMTP_HOST", raising=False)
        assert N.notify([J()]) == []


# ================================================================= main flow ===
def test_partial_delivery_marks_only_delivered_jobs(env, monkeypatch):
    feed, sent, run = env

    def half(jobs):
        sent.append([j.title for j in jobs])
        return jobs[:1]                      # only the first job got through
    monkeypatch.setattr(MAIN, "notify", half)
    feed["jobs"] = [FlowJob(1, title="SOC Analyst"), FlowJob(2, title="SASE Engineer")]
    run()
    assert sent[-1] == ["SOC Analyst", "SASE Engineer"] or sent[-1] == ["SASE Engineer", "SOC Analyst"]
    delivered_first = sent[-1][0]
    run()
    assert len(sent) == 2 and len(sent[-1]) == 1 and sent[-1][0] != delivered_first  # only the missed one
    run()
    assert len(sent) == 2      # both now delivered: nothing more is sent


def test_partial_delivery_tracker_and_log_have_only_delivered(env, monkeypatch):
    feed, sent, run = env
    monkeypatch.setattr(MAIN, "notify", lambda jobs: jobs[:1])
    feed["jobs"] = [FlowJob(1, title="SOC Analyst"), FlowJob(2, title="SASE Engineer")]
    run()
    rows = tracker._read_existing(MAIN.TRACKER_FILE)
    lines = MAIN.SENT_LOG.read_text("utf-8").splitlines()
    assert len(rows) == 1 and len(lines) == 1


class TestPcMark:
    def test_mark_advances_only_when_nothing_held_back(self):
        assert MAIN.should_advance_pc_mark([], [])
        assert not MAIN.should_advance_pc_mark([], ["deferred job"])
        assert not MAIN.should_advance_pc_mark(["undelivered job"], [])

    def test_job_held_back_stays_inside_cutoff_when_mark_kept(self):
        posted = date(2026, 12, 1)
        run1 = datetime(2026, 12, 2, 6, tzinfo=timezone.utc)
        # mark not advanced (jobs were deferred) -> the cutoff for later runs still covers the job
        for days in (1, 2, 5):
            assert posted >= MAIN.pc_cutoff(run1 + timedelta(days=days), run1.isoformat())


# ================================================================= dashboard ===
def _dashboard(tmp_path, jobs):
    tr = tmp_path / "t.xlsx"
    tracker.update_tracker(tr, jobs)
    out = tmp_path / "index.html"
    report.write_dashboard(tr, out)
    text = out.read_text("utf-8")
    data = re.search(r"const jobs = (.*?);\nfunction", text, re.S).group(1)
    return text, json.loads(data)


class TestDashboard:
    def test_ampersand_in_title_survives(self, tmp_path):
        _, rows = _dashboard(tmp_path, [J(title="Risk & Compliance Security Engineer")])
        assert rows[0]["t"] == "Risk & Compliance Security Engineer"

    def test_script_tag_in_title_cannot_close_the_script(self, tmp_path):
        text, rows = _dashboard(tmp_path, [J(title="</script><img src=x onerror=alert(1)>")])
        assert text.count("</script>") == 1 and rows[0]["t"].startswith("</script>")

    def test_links_are_escaped_and_http_only(self, tmp_path):
        text, _ = _dashboard(tmp_path, [J(url="javascript:alert(1)")])
        assert "esc(safeUrl(j.u))" in text and "/^https?:[/][/]/i" in text

    def test_placeholders_in_data_are_not_replaced(self, tmp_path):
        _, rows = _dashboard(tmp_path, [J(title="__COUNT__ __STAMP__ Security Engineer")])
        assert rows[0]["t"] == "__COUNT__ __STAMP__ Security Engineer"


# =================================================================== tracker ===
class TestTracker:
    def test_user_notes_kept_exactly(self, tmp_path):
        from openpyxl import load_workbook
        tr = tmp_path / "t.xlsx"
        tracker.update_tracker(tr, [J(source_id="1")])
        wb = load_workbook(tr)
        ws = wb["Tracker"]
        ws.cell(row=2, column=10, value="+91 call recruiter")
        ws.cell(row=2, column=8, value="Yes")
        wb.save(tr)
        for i in range(2, 5):                       # several later runs
            tracker.update_tracker(tr, [J(source_id=str(i))])
        row = next(r for r in tracker._read_existing(tr) if r["Notes"])
        assert row["Notes"] == "+91 call recruiter" and row["Applied?"] == "Yes"

    def test_user_note_starting_with_equals_is_not_a_formula(self, tmp_path):
        from openpyxl import load_workbook
        tr = tmp_path / "t.xlsx"
        tracker.update_tracker(tr, [J(source_id="1")])
        wb = load_workbook(tr)
        wb["Tracker"].cell(row=2, column=10, value="=HYPERLINK(\"x\")")
        wb["Tracker"].cell(row=2, column=10).data_type = "s"
        wb.save(tr)
        tracker.update_tracker(tr, [J(source_id="2")])
        cell = load_workbook(tr)["Tracker"].cell(row=3, column=10)
        assert cell.data_type == "s"

    def test_bot_written_fields_still_defused(self, tmp_path):
        tr = tmp_path / "t.xlsx"
        tracker.update_tracker(tr, [J(title="=cmd|' /C calc'!A0")])
        assert tracker._read_existing(tr)[0]["Position"].startswith("'=")

    def test_each_corruption_keeps_its_own_backup(self, tmp_path):
        tr = tmp_path / "tracker.xlsx"
        tr.write_bytes(b"garbage-1")
        tracker.update_tracker(tr, [J(source_id="1")])
        tr.write_bytes(b"garbage-2")
        tracker.update_tracker(tr, [J(source_id="2")])
        backups = sorted(p.read_bytes() for p in tmp_path.glob("tracker.corrupt-*.xlsx"))
        assert backups == [b"garbage-1", b"garbage-2"]


# =============================================================== http client ===
class TestHttp:
    class R:
        def __init__(self, code=200, body=ValueError("not json")):
            self.status_code, self.headers, self._body = code, {}, body

        def raise_for_status(self):
            pass

        def json(self):
            if isinstance(self._body, Exception):
                raise self._body
            return self._body

    def test_non_json_200_fails_fast(self, monkeypatch):
        n = []
        monkeypatch.setattr(H.requests, "request", lambda *a, **k: n.append(1) or self.R())
        monkeypatch.setattr(H.time, "sleep", lambda s: None)
        with pytest.raises(H.HttpError, match="not JSON"):
            H.get_json("https://x.test/api")
        assert len(n) == 1

    def test_5xx_still_retried(self, monkeypatch):
        n = []

        def req(*a, **k):
            n.append(1)
            return self.R(503) if len(n) < 3 else self.R(200, {"ok": 1})
        monkeypatch.setattr(H.requests, "request", req)
        monkeypatch.setattr(H.time, "sleep", lambda s: None)
        assert H.get_json("https://x.test/api") == {"ok": 1} and len(n) == 3

    def test_4xx_not_retried(self, monkeypatch):
        monkeypatch.setattr(H.time, "sleep", lambda s: None)
        H._last_hit.clear()
        n = []
        monkeypatch.setattr(H.requests, "request", lambda *a, **k: n.append(1) or self.R(418))
        with pytest.raises(H.HttpError, match="permanent"):
            H.get_json("https://x.test/api")
        assert len(n) == 1

    def test_politeness_spaces_threads_on_same_host(self, monkeypatch):
        monkeypatch.setattr(H, "PER_HOST_DELAY", 0.05)
        H._last_hit.clear()
        stamps = []
        lock = threading.Lock()

        def hit():
            H._politeness_wait("https://same.test/x")
            with lock:
                stamps.append(time.monotonic())
        ts = [threading.Thread(target=hit) for _ in range(4)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        stamps.sort()
        gaps = [b - a for a, b in zip(stamps, stamps[1:])]
        assert min(gaps) >= 0.04, gaps
