"""scripts/start_fresh_copy.py turns a clone into a clean copy for a new owner (2026-12-17)."""
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import start_fresh_copy as F  # noqa: E402

from src.main import pc_cutoff  # noqa: E402


@pytest.fixture
def clone(tmp_path, monkeypatch):
    (tmp_path / "config").mkdir()
    shutil.copy(REPO / "config" / "settings.yaml", tmp_path / "config" / "settings.yaml")
    (tmp_path / "state").mkdir()
    (tmp_path / "docs").mkdir()
    for rel in F.OWNER_STATE + ["state/workday_facets.json", "state/oracle_facets.json"]:
        (tmp_path / rel).write_text("old owner's data", "utf-8")
    for name in ("README.md", "HANDOFF.md", "ISSUES_LOG.md", "AGENTS.md", "CLAUDE.md", "REQUIREMENTS.md"):
        (tmp_path / name).write_text(f"# original {name}\n", "utf-8")
    monkeypatch.setattr(F, "ROOT", tmp_path)
    return tmp_path


def test_fresh_copy_for_software(clone):
    assert F.main(["--profile", "software_development"]) == 0
    settings = (clone / "config" / "settings.yaml").read_text("utf-8")
    assert "\nactive_profile: software_development" in settings
    for rel in F.OWNER_STATE:
        assert not (clone / rel).exists(), rel                       # previous owner's memory gone
    assert (clone / "state/workday_facets.json").exists()            # company India filters kept
    assert (clone / "state/oracle_facets.json").exists()
    mark = (clone / "state/last_pc_run.txt").read_text("utf-8")
    now = datetime.now(timezone.utc)
    assert (now.date() - pc_cutoff(now, mark)).days == 14            # first PC run looks back 14 days
    agents = (clone / "AGENTS.md").read_text("utf-8")
    assert "software development" in agents and "Never ask for, print, store or commit the Telegram" in agents
    assert "MORE than **2 years**" in (clone / "REQUIREMENTS.md").read_text("utf-8")
    for name in ("README.md", "HANDOFF.md", "ISSUES_LOG.md"):
        body = (clone / name).read_text("utf-8")
        assert body.startswith(F.MARKER) and f"# original {name}" in body


def test_second_run_changes_nothing(clone):
    assert F.main(["--profile", "software_development"]) == 0
    readme = (clone / "README.md").read_text("utf-8")
    (clone / "tracker.xlsx").write_text("her own tracker", "utf-8")
    assert F.main(["--profile", "software_development"]) == 0
    assert (clone / "tracker.xlsx").read_text("utf-8") == "her own tracker"   # her data is safe
    assert (clone / "README.md").read_text("utf-8") == readme


def test_bad_input_changes_nothing(clone):
    before = (clone / "config" / "settings.yaml").read_text("utf-8")
    assert F.main(["--profile", "no_such_profile"]) == 1
    assert F.main(["--profile", "software_development", "--lookback-days", "20"]) == 1
    assert (clone / "config" / "settings.yaml").read_text("utf-8") == before
    assert (clone / "state/seen_jobs.json").exists()


def test_label_read_without_yaml_library():
    text = (REPO / "config" / "settings.yaml").read_text("utf-8")
    assert F.label_of(text, "software_development") == "software development"
    assert F.label_of(text, "cybersecurity") == "cybersecurity"      # no search: section -> name
    assert F.label_of(text, "nope") == ""


def test_other_profile_gets_generic_requirements(clone):
    assert F.main(["--profile", "data_engineering"]) == 0
    req = (clone / "REQUIREMENTS.md").read_text("utf-8")
    assert "profile `data_engineering`" in req and "2 years" not in req
