"""Owner, 2026-12-22: seen jobs are forgotten 30 days after they were first seen (was 180).
A job still listed after that is new again: the freshness rule keeps it silent when its
date is known and old; a job with no date is sent again."""
import json
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import state as ST  # noqa: E402
from tests.test_main_flow import J, TODAY, env  # noqa: E402,F401  (fixture)


def test_retention_is_30_days(tmp_path):
    p = tmp_path / "s.json"
    p.write_text(json.dumps({"old": (TODAY - timedelta(days=31)).isoformat(),
                             "kept": (TODAY - timedelta(days=29)).isoformat()}), "utf-8")
    ST.SeenStore(p).save()
    assert set(json.loads(p.read_text("utf-8"))) == {"kept"}


def _age_state(path, days):
    data = json.loads(path.read_text("utf-8"))
    old = (TODAY - timedelta(days=days)).isoformat()
    path.write_text(json.dumps({k: (old if not k.startswith("posted:") else v) for k, v in data.items()}), "utf-8")
    ST.SeenStore(path).save()          # the end-of-run save prunes it, as on a real later day
    assert not [k for k in json.loads(path.read_text("utf-8")) if not k.startswith("posted:")]


def test_open_job_with_old_known_date_stays_silent_after_30_days(env):
    feed, sent, run = env
    from src import main as M
    feed["jobs"] = [J(1, posted=(TODAY - timedelta(days=2)).isoformat())]
    run()
    n = len(sent)
    _age_state(M.STATE_FILE, 31)                     # first seen 31 days ago -> forgotten on save
    M.SENT_LOG.unlink()
    feed["jobs"] = [J(1, posted=(TODAY - timedelta(days=33)).isoformat())]   # still listed, old date
    run()
    assert len(sent) == n                            # freshness rule: remembered silently


def test_open_job_without_a_date_is_sent_again_after_30_days(env):
    feed, sent, run = env
    from src import main as M
    feed["jobs"] = [J(2, posted="")]
    feed["jobs"][0].posted_at = ""
    run()
    n = len(sent)
    _age_state(M.STATE_FILE, 31)
    M.SENT_LOG.unlink()
    run()
    assert len(sent) == n + 1
