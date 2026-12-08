import sys
from datetime import date, datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import main as M  # noqa: E402
from src.models import Company  # noqa: E402


def test_where_defaults():
    assert Company(name="A", ats="workday", slug="a").where == "pc"
    assert Company(name="B", ats="greenhouse", slug="b").where == "github"
    assert Company(name="C", ats="sitemap", slug="c", runner="pc").where == "pc"


def test_pc_cutoff_since_last_run():
    now = datetime(2026, 12, 10, 14, 0, tzinfo=timezone.utc)
    assert M.pc_cutoff(now, "2026-12-09T14:00:00+00:00") == date(2026, 12, 8)   # daily run: yesterday's posts included
    assert M.pc_cutoff(now, "2026-12-06T14:00:00+00:00") == date(2026, 12, 5)   # skipped days still covered
    assert M.pc_cutoff(now, "") == date(2026, 12, 9)                            # first run: last ~24h
    assert M.pc_cutoff(now, "2026-10-01T00:00:00+00:00") == date(2026, 11, 26)  # never older than 14 days


def test_every_configured_company_runs_somewhere():
    cos = M.load_companies()
    assert {c.where for c in cos} <= {"github", "pc"}
    assert any(c.where == "pc" for c in cos) and any(c.where == "github" for c in cos)
