"""Owner, 2026-12-22 (option A): a seen job whose RELATIVE posting date (Workday "Posted Today",
"Posted N Days Ago") is at least 2 days later than the day it was first seen alerts again.
Normal ageing keeps the same date; "30+ Days Ago", weeks and months never count."""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.dates import relative_posted  # noqa: E402
from tests.test_main_flow import J, TODAY, env  # noqa: E402,F401  (fixture)

D = date(2026, 12, 22)


def test_relative_posted_day_exact_only():
    assert relative_posted("Posted Today", D) == D
    assert relative_posted("Posted Yesterday", D) == D - timedelta(days=1)
    assert relative_posted("Posted 3 Days Ago", D) == D - timedelta(days=3)
    for vague in ("Posted 30+ Days Ago", "Posted 2 Weeks Ago", "Posted a month ago", "2026-12-20", "", None):
        assert relative_posted(vague, D) is None, vague


def _first_seen(path, fp, days_ago):
    data = json.loads(path.read_text("utf-8"))
    data[fp] = (TODAY - timedelta(days=days_ago)).isoformat()
    path.write_text(json.dumps(data), "utf-8")


def _setup(env, posted):
    feed, sent, run = env
    feed["jobs"] = [J(7, posted=posted)]
    run()
    return feed, sent, run, feed["jobs"][0].fingerprint


def test_repost_with_fresh_relative_date_alerts_again(env):
    from src import main as M
    feed, sent, run, fp = _setup(env, "Posted 30+ Days Ago")    # first seen as an old posting: silent
    assert sent == []
    _first_seen(M.STATE_FILE, fp, 10)
    feed["jobs"] = [J(7, posted="Posted Today")]                # same id, now "Posted Today"
    assert run() == ["Security Engineer"]
    n = len(sent)
    run()                                                       # remembered again: no repeat
    assert len(sent) == n


def test_normal_ageing_does_not_realert(env):
    from src import main as M
    feed, sent, run, fp = _setup(env, "Posted Today")
    n = len(sent)
    _first_seen(M.STATE_FILE, fp, 1)                            # next day: "Posted Yesterday" = same date
    feed["jobs"] = [J(7, posted="Posted Yesterday")]
    run()
    _first_seen(M.STATE_FILE, fp, 5)
    feed["jobs"] = [J(7, posted="Posted 5 Days Ago")]
    run()
    assert len(sent) == n


def test_one_day_shift_is_not_a_repost(env):
    from src import main as M
    feed, sent, run, fp = _setup(env, "Posted 30+ Days Ago")
    _first_seen(M.STATE_FILE, fp, 1)                            # "Posted Today" only 1 day after first seen
    feed["jobs"] = [J(7, posted="Posted Today")]
    run()
    assert sent == []
    _first_seen(M.STATE_FILE, fp, 2)                            # 2 days: counts
    M.SENT_LOG.unlink(missing_ok=True)
    feed["jobs"] = [J(7, posted="Posted Today")]
    assert run() == ["Security Engineer"]


def test_thirty_plus_days_never_realerts(env):
    from src import main as M
    feed, sent, run, fp = _setup(env, "Posted 30+ Days Ago")
    _first_seen(M.STATE_FILE, fp, 20)
    run()
    assert sent == []


def test_state_merge_bringing_back_old_first_seen_does_not_realert_again(env):
    """Review 2026-12-22: a PC/GitHub merge keeps the EARLIEST first-seen date. The repost's own date
    is stored as posted:<id> (merged by the latest date), so the same repost can't alert twice."""
    from src import main as M
    feed, sent, run, fp = _setup(env, "Posted 30+ Days Ago")
    _first_seen(M.STATE_FILE, fp, 10)
    feed["jobs"] = [J(7, posted="Posted Today", loc="India")]   # unreadable city: 30-day rule can't hold it
    assert run() == ["Security Engineer"]
    n = len(sent)
    _first_seen(M.STATE_FILE, fp, 10)                           # merge brought back the old first-seen date
    M.SENT_LOG.unlink()
    for _ in range(2):
        run()
    assert len(sent) == n


def test_old_posted_date_does_not_cause_a_realert_loop(env):
    from src import main as M
    feed, sent, run, fp = _setup(env, "Posted 30+ Days Ago")
    _first_seen(M.STATE_FILE, fp, 10)
    _first_seen(M.STATE_FILE, "posted:" + fp, 40)               # an older stored date
    feed["jobs"] = [J(7, posted="Posted Today", loc="India")]
    assert run() == ["Security Engineer"]
    n = len(sent)
    M.SENT_LOG.unlink()
    for _ in range(2):
        run()
    assert len(sent) == n
