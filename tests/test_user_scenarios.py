"""User-level scenarios: whole bot runs as the user experiences them.

Only the network is faked: a fake Greenhouse job board (what companies publish)
and a fake Telegram (what lands on the user's phone). Everything else is the real
code path: adapter -> matcher -> seen-store -> Telegram text + Excel -> tracker ->
dashboard -> daily digest -> health check, plus the real git save step from the
GitHub workflow for the PC + GitHub scenario.

The fake Telegram rejects malformed HTML with HTTP 400, like the real one.
"""
import html.parser
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import digest as DIGEST  # noqa: E402
from src import http_client as H  # noqa: E402
from src import main as M  # noqa: E402
from src import notifier as N  # noqa: E402
from src import tracker  # noqa: E402
from src.models import Company  # noqa: E402

TODAY = datetime.now(timezone.utc).date()


# ------------------------------------------------------------ fake world ---
class FakeTelegramPhone:
    """Records what the user would see. Validates HTML like Telegram does."""
    ALLOWED = {"b", "strong", "i", "em", "u", "s", "a", "code", "pre"}

    def __init__(self):
        self.messages, self.files, self.down, self.fail_after = [], [], False, None
        self.calls = 0

    def _valid_html(self, text):
        stack, ok = [], [True]
        allowed = self.ALLOWED

        class P(html.parser.HTMLParser):
            def handle_starttag(self, tag, attrs):
                if tag not in allowed:
                    ok[0] = False
                stack.append(tag)

            def handle_endtag(self, tag):
                if not stack or stack.pop() != tag:
                    ok[0] = False
        p = P(convert_charrefs=True)
        p.feed(text)
        p.close()
        # A raw "<" or "&" that is not part of a tag/entity is also rejected by Telegram.
        bare = re.sub(r"<[^<>]*>|&(?:amp|lt|gt|quot|#\d+);", "", text)
        return ok[0] and not stack and "<" not in bare and ">" not in bare and "&" not in bare

    def post(self, url, json=None, data=None, files=None, timeout=None):
        self.calls += 1
        if self.down or (self.fail_after is not None and self.calls > self.fail_after):
            raise requests.ConnectionError("telegram unreachable")
        if url.endswith("/sendDocument"):
            import openpyxl
            fh = files["document"][1]
            wb = openpyxl.load_workbook(fh)
            rows = [r for r in wb.active.iter_rows(min_row=2, values_only=True)]
            self.files.append({"caption": data["caption"], "name": files["document"][0], "rows": rows})
            return _Resp(200)
        text = json["text"]
        if len(text) > 4096 or (json.get("parse_mode") == "HTML" and not self._valid_html(text)):
            return _Resp(400)
        self.messages.append(text)
        return _Resp(200)

    def all_text(self):
        return "\n".join(self.messages)


class _Resp:
    def __init__(self, code):
        self.status_code = code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")

    def json(self):
        return {}


class FakeJobBoards:
    """Greenhouse boards: slug -> list of postings. A board can be 'down'."""
    def __init__(self):
        self.boards, self.down = {}, set()

    def add(self, slug, jid, title, location="Bengaluru, India",
            content="<p>Requirements: 2+ years of experience in security operations.</p>",
            posted=None):
        self.boards.setdefault(slug, []).append({
            "id": jid, "title": title, "absolute_url": f"https://boards.greenhouse.io/{slug}/jobs/{jid}",
            "location": {"name": location}, "content": content,
            "first_published": (posted or TODAY.isoformat()) + "T09:00:00Z",
            "offices": [], "departments": [{"name": "Security"}],
        })

    def request(self, method, url, params=None, json=None, headers=None, timeout=None):
        m = re.match(r"https://boards-api\.greenhouse\.io/v1/boards/([^/]+)/jobs", url)
        if not m:
            raise requests.ConnectionError(f"unexpected host in test: {url}")
        slug = m.group(1)
        if slug in self.down:
            return _HttpResp(404, None)
        return _HttpResp(200, {"jobs": list(self.boards.get(slug, []))})


class _HttpResp:
    def __init__(self, code, body):
        self.status_code, self._body, self.headers = code, body, {}

    def raise_for_status(self):
        pass

    def json(self):
        return self._body


@pytest.fixture
def world(tmp_path, monkeypatch):
    """A fresh install of the bot in tmp_path, wired to fake job boards and a fake phone."""
    shutil.copytree(ROOT / "config", tmp_path / "config")
    (tmp_path / "state").mkdir()
    for name, val in {"ROOT": tmp_path, "STATE_FILE": tmp_path / "state" / "seen_jobs.json",
                      "TRACKER_FILE": tmp_path / "tracker.xlsx",
                      "SENT_LOG": tmp_path / "state" / "sent_log.jsonl",
                      "HEALTH_FILE": tmp_path / "state" / "health.json",
                      "DIGEST_MARK": tmp_path / "state" / "last_digest.txt",
                      "PC_MARK": tmp_path / "state" / "last_pc_run.txt"}.items():
        monkeypatch.setattr(M, name, val)
    companies = [Company(name="Acme Security", ats="greenhouse", slug="acme"),
                 Company(name="Globex", ats="greenhouse", slug="globex"),
                 Company(name="Zscaler", ats="greenhouse", slug="zscaler")]   # excluded by settings
    monkeypatch.setattr(M, "load_companies", lambda: companies)
    boards, phone = FakeJobBoards(), FakeTelegramPhone()
    monkeypatch.setattr(H.requests, "request", boards.request)
    monkeypatch.setattr(H.time, "sleep", lambda s: None)
    monkeypatch.setattr(N.requests, "post", phone.post)
    monkeypatch.setattr(N.time, "sleep", lambda s: None)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:fake")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "42")
    for v in ("SMTP_HOST", "EMAIL_MODE"):
        monkeypatch.delenv(v, raising=False)
    clock = {"eod": False}
    monkeypatch.setattr(M.digest, "is_end_of_day_run", lambda *a, **k: clock["eod"])
    monkeypatch.setattr(M, "_digest_day", lambda now: now.astimezone(M.IST).date())

    def run(*flags, expect=0):
        monkeypatch.setattr(sys, "argv", ["main", *flags])
        assert M.main() == expect
    return boards, phone, run, clock, tmp_path


def tracker_rows(tmp):
    return tracker._read_existing(tmp / "tracker.xlsx") if (tmp / "tracker.xlsx").exists() else []


# ============================================================== scenarios ===
def test_s1_fresh_install_seed_then_only_new_jobs(world):
    boards, phone, run, clock, tmp = world
    boards.add("acme", 1, "SOC Analyst")
    boards.add("acme", 2, "Cloud Security Engineer")
    run("--seed")
    assert phone.messages == [] and phone.files == []          # seed sends NOTHING
    boards.add("globex", 3, "Application Security Engineer")
    run()
    assert len(phone.messages) == 1
    assert "Application Security Engineer" in phone.messages[0]
    assert "SOC Analyst" not in phone.all_text()


def test_s2_normal_day_alerts_excel_and_one_digest(world):
    boards, phone, run, clock, tmp = world
    boards.add("acme", 1, "SOC Analyst")
    boards.add("globex", 2, "Network Security Engineer", location="Remote - Worldwide")
    run()                                                      # 10:16 run
    assert len(phone.messages) == 1 and len(phone.files) == 1
    msg = phone.messages[0]
    assert "SOC Analyst" in msg and "Network Security Engineer" in msg
    assert 'href="https://boards.greenhouse.io/acme/jobs/1"' in msg   # direct apply link
    assert len(phone.files[0]["rows"]) == 2
    run()                                                      # 14:16: nothing new
    assert len(phone.messages) == 1 and len(phone.files) == 1
    boards.add("acme", 3, "Vulnerability Analyst")
    run()                                                      # 18:16: one new job
    assert len(phone.messages) == 2 and "Vulnerability Analyst" in phone.messages[1]
    assert "SOC Analyst" not in phone.messages[1]              # never repeated
    clock["eod"] = True
    run()                                                      # 22:16: daily digest
    digests = [f for f in phone.files if "Daily digest" in f["caption"]]
    assert len(digests) == 1 and len(digests[0]["rows"]) == 3
    assert digests[0]["rows"][0][4] == "remote · global"       # remote first
    run()                                                      # a late second run in the window
    assert len([f for f in phone.files if "Daily digest" in f["caption"]]) == 1
    assert len(tracker_rows(tmp)) == 3
    dash = (tmp / "docs" / "index.html").read_text("utf-8")
    assert "3 jobs tracked" in dash


def test_s3_filters_work_end_to_end(world):
    boards, phone, run, clock, tmp = world
    boards.add("acme", 1, "Security Engineer",
               content="<p>With over 20 years of experience in cybersecurity, Acme Security is a leader.</p>"
                       "<h3>Requirements</h3><ul><li>1-3 years of experience with firewalls</li></ul>")
    boards.add("acme", 2, "Senior Security Engineer",
               content="<h3>Requirements</h3><ul><li>8+ years in a security engineering role</li></ul>")
    boards.add("acme", 3, "SOC Analyst", location="Remote - US")
    boards.add("acme", 4, "Distributed Systems Security Engineer", location="")
    boards.add("acme", 5, "Director, Security Operations")
    boards.add("acme", 6, "Account Executive")
    boards.add("zscaler", 7, "ZIA Security Engineer")
    boards.add("globex", 8, "Cloud Security Engineer", location="Remote - APAC (excluding India)")
    boards.add("globex", 9, "Security Analyst", location="Pune, India",
               content="<p>Requires five (5) years of experience in a SOC.</p>")
    run()
    text = phone.all_text()
    assert "Security Engineer</a>" in text                      # junior job despite company boilerplate
    for absent in ("Senior Security Engineer", "SOC Analyst", "Distributed Systems", "Director",
                   "Account Executive", "ZIA", "Cloud Security Engineer", "Security Analyst"):
        assert absent not in text, absent
    assert len(tracker_rows(tmp)) == 1


def test_s4_telegram_outage_then_recovery_no_loss_no_repeat(world):
    boards, phone, run, clock, tmp = world
    boards.add("acme", 1, "SOC Analyst")
    phone.down = True
    run()
    assert phone.messages == [] and tracker_rows(tmp) == []     # nothing claimed as sent
    assert not (tmp / "state" / "sent_log.jsonl").exists()
    phone.down = False
    run()
    assert len(phone.messages) == 1 and "SOC Analyst" in phone.messages[0]
    run()
    assert len(phone.messages) == 1                             # not repeated afterwards


def test_s5_telegram_dies_mid_batch_only_missing_jobs_retried(world):
    boards, phone, run, clock, tmp = world
    for i in range(40):
        boards.add("acme", i, f"Security Engineer {i:02d} " + "x" * 120)
    phone.fail_after = 1                                        # first message only, then outage
    run()
    first = phone.messages[0]
    got_first = set(re.findall(r"Security Engineer (\d\d)", first))
    assert 0 < len(got_first) < 40
    assert len(tracker_rows(tmp)) == len(got_first)             # tracker = what really arrived
    phone.fail_after = None
    run()
    retried = set(re.findall(r"Security Engineer (\d\d)", "\n".join(phone.messages[1:])))
    assert retried.isdisjoint(got_first)                        # nothing the user already has
    assert got_first | retried == {f"{i:02d}" for i in range(40)}  # nothing lost


def test_s6_odd_titles_all_reach_the_phone(world):
    boards, phone, run, clock, tmp = world
    odd = ['Risk & Compliance Security Engineer', 'Security Engineer <Cloud>',
           'Security Engineer "Zero Trust"', 'Security Engineer 🔐 (SASE)',
           'Security Engineer ' + 'L' * 5000, '=HYPERLINK("http://evil") Security Engineer']
    for i, t in enumerate(odd):
        boards.add("acme", i, t)
    boards.boards["acme"][2]["absolute_url"] = 'https://x.test/job?a=1&b="2"'
    run()
    text = phone.all_text()
    assert "Risk &amp; Compliance" in text and "&lt;Cloud&gt;" in text and "🔐" in text
    assert len(tracker_rows(tmp)) == len(odd)
    rows = {r["Position"] for r in tracker_rows(tmp)}
    assert "'=HYPERLINK(\"http://evil\") Security Engineer" in rows   # defused in Excel
    run()
    assert phone.calls == len(phone.messages) + len(phone.files)    # no failed sends, no retries


def test_s7_user_edits_in_tracker_survive_later_runs(world):
    from openpyxl import load_workbook
    boards, phone, run, clock, tmp = world
    boards.add("acme", 1, "SOC Analyst")
    run()
    wb = load_workbook(tmp / "tracker.xlsx")
    ws = wb["Tracker"]
    ws.cell(row=2, column=8, value="Yes")
    ws.cell(row=2, column=9, value="2026-12-09")
    ws.cell(row=2, column=10, value="+91 98xxxx — HR called, interview Fri")
    wb.save(tmp / "tracker.xlsx")
    for i in range(2, 5):
        boards.add("globex", i, f"Security Analyst {i}")
        run()
    row = next(r for r in tracker_rows(tmp) if r["Position"] == "SOC Analyst")
    assert (row["Applied?"], row["Applied Date"], row["Notes"]) == \
        ("Yes", "2026-12-09", "+91 98xxxx — HR called, interview Fri")
    assert tracker_rows(tmp)[0]["Position"] == "Security Analyst 4"   # newest on top
    assert '"a": "Yes"' in (tmp / "docs" / "index.html").read_text("utf-8")   # dashboard shows Applied


def test_s8_flood_is_capped_and_rest_arrives_next_run(world):
    boards, phone, run, clock, tmp = world
    for i in range(70):
        boards.add("acme", i, f"Security Engineer {i:02d}")
    run()
    first = set(re.findall(r"Security Engineer (\d\d)", phone.all_text()))
    assert len(first) == 60
    n = len(phone.messages)
    run()
    second = set(re.findall(r"Security Engineer (\d\d)", "\n".join(phone.messages[n:])))
    assert len(second) == 10 and first.isdisjoint(second)
    run()
    assert len(tracker_rows(tmp)) == 70


def test_s9_broken_company_warns_once_a_day(world):
    boards, phone, run, clock, tmp = world
    boards.down.add("globex")
    boards.add("acme", 1, "SOC Analyst")
    for _ in range(4):
        run()
    warnings = [m for m in phone.messages if "health check" in m]
    assert len(warnings) == 1 and "Globex" in warnings[0] and "failed 3 runs" in warnings[0]


def test_s10_dry_run_changes_nothing_and_sends_nothing(world, capsys):
    boards, phone, run, clock, tmp = world
    boards.add("acme", 1, "SOC Analyst")
    before = sorted(p.name for p in tmp.rglob("*"))
    run("--dry-run")
    assert phone.calls == 0
    assert sorted(p.name for p in tmp.rglob("*")) == before
    assert "SOC Analyst" in capsys.readouterr().out


def test_s11_old_postings_are_remembered_silently(world):
    boards, phone, run, clock, tmp = world
    boards.add("acme", 1, "SOC Analyst", posted=(TODAY - timedelta(days=40)).isoformat())
    boards.add("acme", 2, "Security Analyst")
    run()
    assert "SOC Analyst" not in phone.all_text() and "Security Analyst" in phone.all_text()
    run()
    assert len(phone.messages) == 1


def test_s12_email_fallback_when_telegram_is_down(world, monkeypatch):
    boards, phone, run, clock, tmp = world
    boards.add("acme", 1, "SOC Analyst")
    monkeypatch.setenv("SMTP_HOST", "smtp.test")
    mails = []
    monkeypatch.setattr(N, "send_email", lambda jobs: mails.append([j.title for j in jobs]) or True)
    run()
    assert mails == []                          # Telegram worked: no duplicate email
    boards.add("acme", 2, "Security Analyst")
    phone.down = True
    run()
    assert mails == [["Security Analyst"]]      # fallback carried the job
    phone.down = False
    run()
    assert "Security Analyst" not in phone.all_text()   # already delivered by email: not resent


# ===================================================== PC + GitHub, real git ===
GIT = shutil.which("git")


def _git(cwd, *a):
    return subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout


def _workflow_save_script():
    """The exact 'Commit updated state' shell script from the GitHub workflow."""
    import yaml
    wf = yaml.safe_load((ROOT / ".github" / "workflows" / "scrape.yml").read_text("utf-8"))
    step = next(s for s in wf["jobs"]["scan"]["steps"] if s.get("name") == "Commit updated state")
    return step["run"].replace('git config merge.jobsentinel-state.driver "python ',
                               f'git config merge.jobsentinel-state.driver "{sys.executable} ')


@pytest.mark.skipif(GIT is None, reason="git not installed")
def test_s13_pc_and_github_same_day_digest_has_both(world, tmp_path_factory, monkeypatch):
    boards, phone, run, clock, _ = world
    # A PC run changes Workday module settings; restore them after this test so other
    # tests (tests/test_workday.py) see the defaults.
    from src.adapters import workday as WD
    for name in ("PER_HOST", "WORKDAY_BUDGET_S", "POSTED_SINCE"):
        monkeypatch.setattr(WD, name, getattr(WD, name))
    base = tmp_path_factory.mktemp("gitworld")
    origin = base / "origin.git"
    _git(base, "init", "-q", "--bare", "-b", "main", str(origin))
    seed = base / "seed"
    _git(base, "clone", "-q", str(origin), str(seed))
    for d in ("config", "scripts", "src"):
        shutil.copytree(ROOT / d, seed / d, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(ROOT / ".gitattributes", seed / ".gitattributes")
    (seed / "state").mkdir()
    (seed / "state" / "seen_jobs.json").write_text("{}", "utf-8")
    (seed / "state" / "sent_log.jsonl").write_text("", "utf-8")
    tracker.update_tracker(seed / "tracker.xlsx", [])
    for c in (seed,):
        _git(c, "config", "user.email", "t@t"), _git(c, "config", "user.name", "t")
    _git(seed, "add", "-A"), _git(seed, "commit", "-qm", "base"), _git(seed, "push", "-q", "origin", "HEAD:main")

    def clone(name):
        d = base / name
        _git(base, "clone", "-q", str(origin), str(d))
        _git(d, "config", "user.email", "t@t"), _git(d, "config", "user.name", "t")
        return d
    pc, gh = clone("pc"), clone("gh")

    def bot_run_in(repo, *flags):
        for name, rel in {"ROOT": "", "STATE_FILE": "state/seen_jobs.json", "TRACKER_FILE": "tracker.xlsx",
                          "SENT_LOG": "state/sent_log.jsonl", "HEALTH_FILE": "state/health.json",
                          "DIGEST_MARK": "state/last_digest.txt", "PC_MARK": "state/last_pc_run.txt"}.items():
            monkeypatch.setattr(M, name, repo / rel if rel else repo)
        run(*flags)

    def save_like_github(repo):
        env = dict(os.environ, GITHUB_REF_NAME="main")
        r = subprocess.run(["bash", "-e", "-c", _workflow_save_script()], cwd=repo, env=env,
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr

    # As in production: some companies are scanned only by the PC, the rest only by GitHub.
    monkeypatch.setattr(M, "load_companies", lambda: [
        Company(name="Acme Security", ats="greenhouse", slug="acme", runner="pc"),
        Company(name="Globex", ats="greenhouse", slug="globex")])
    boards.add("acme", 1, "SOC Analyst")            # the PC run finds this one
    bot_run_in(pc, "--where", "pc")
    boards.add("globex", 2, "Security Analyst")     # the GitHub run (same day) finds this one
    bot_run_in(gh)
    assert "SOC Analyst" in phone.messages[-2] and "Security Analyst" in phone.messages[-1]
    save_like_github(pc)                             # both save at about the same time
    save_like_github(gh)
    _git(gh, "pull", "-q", "origin", "main")
    seen = json.loads((gh / "state" / "seen_jobs.json").read_text("utf-8"))
    log_titles = [json.loads(l)["title"] for l in (gh / "state" / "sent_log.jsonl").read_text("utf-8").splitlines()]
    assert len(seen) == 2
    assert sorted(log_titles) == ["SOC Analyst", "Security Analyst"]   # both runs' lines kept
    assert {r["Position"] for r in tracker._read_existing(gh / "tracker.xlsx")} == {"SOC Analyst", "Security Analyst"}
    clock["eod"] = True
    n = len(phone.files)
    bot_run_in(gh)
    digest = [f for f in phone.files[n:] if "Daily digest" in f["caption"]]
    assert len(digest) == 1 and sorted(r[2] for r in digest[0]["rows"]) == ["SOC Analyst", "Security Analyst"]


# ====================================================== dashboard, browser ===
NODE = shutil.which("node")


def _has_playwright():
    if not NODE:
        return False
    return subprocess.run([NODE, "-e", "require('playwright')"], capture_output=True).returncode == 0


@pytest.mark.skipif(not _has_playwright(), reason="node + playwright not available")
def test_s14_phone_dashboard_in_a_real_browser(world):
    boards, phone, run, clock, tmp = world
    boards.add("acme", 1, "Risk & Compliance Security Engineer")
    boards.add("globex", 2, "</script><img src=x onerror=window.__pwned=1> Security Engineer")
    boards.add("globex", 3, "SOC Analyst")
    boards.boards["globex"][1]["absolute_url"] = "javascript:window.__pwned=2"
    run()
    page = tmp / "docs" / "index.html"
    script = r"""
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 390, height: 844 } });
  const errors = []; p.on('pageerror', e => errors.push(String(e)));
  await p.goto('file://' + process.argv[1]);
  const titles = await p.$$eval('.card a', as => as.map(a => [a.textContent, a.getAttribute('href')]));
  await p.fill('#q', 'soc');
  const filtered = await p.$$eval('.card a', as => as.map(a => a.textContent));
  const pwned = await p.evaluate(() => window.__pwned || 0);
  console.log(JSON.stringify({ titles, filtered, pwned, errors }));
  await b.close();
})();
"""
    out = subprocess.run([NODE, "-e", script, str(page)], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr
    res = json.loads(out.stdout.strip().splitlines()[-1])
    texts = [t for t, _ in res["titles"]]
    assert "Risk & Compliance Security Engineer" in texts
    assert any(t.startswith("</script>") for t in texts)          # shown as text, not executed
    hrefs = dict(res["titles"])
    assert all(h.startswith("https://") or h == "#" for h in hrefs.values())
    assert res["filtered"] == ["SOC Analyst"]
    assert res["pwned"] == 0 and res["errors"] == []


def test_s15_software_copy_end_to_end(world):
    # 2026-12-17: a copy with active profile software_development (a friend's bot), whole run
    boards, phone, run, clock, tmp = world
    boards.add("acme", 1, "Backend Engineer")
    boards.add("acme", 2, "Frontend Developer")
    boards.add("acme", 3, "SOC Analyst")
    boards.add("acme", 4, "Full Stack Developer (React, Node)")
    boards.add("acme", 5, "Software Engineer", content="<p>Minimum 4 years of experience in Java.</p>")
    boards.add("acme", 6, "React Native Developer")
    run("--profile", "software_development")
    text = phone.all_text()
    assert "new software development role(s)" in text
    for sent in ("Backend Engineer", "Full Stack Developer", "React Native Developer"):
        assert sent in text, sent
    for dropped in ("Frontend Developer", "SOC Analyst", "Software Engineer"):
        assert dropped not in text, dropped
    run("--profile", "software_development")
    assert len(phone.messages) == 1                 # nothing sent twice
