"""validate_companies: probing logic and candidates file shape (no network)."""
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import scripts.validate_companies as V  # noqa: E402
from src.models import Company, Job  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def test_candidates_file_is_valid():
    data = yaml.safe_load((ROOT / "config" / "candidates.yaml").read_text("utf-8"))
    names = [c["name"] for c in data["companies"]]
    assert len(names) == len(set(names))
    for c in data["companies"]:
        assert c["ats"] in {"greenhouse", "lever", "ashby", "smartrecruiters", "workday"}
        if c["ats"] == "workday":
            assert c["workday_host"].endswith(".myworkdayjobs.com") and c["workday_path"]
            assert "en-US" not in c["workday_path"]


def test_workday_probe_is_one_request(monkeypatch):
    calls = []

    def fake_post(url, body):
        calls.append((url, body))
        return {"total": 57, "jobPostings": [{"title": "A"}, {"title": "B"}, {"title": "C"}, {"title": "D"}]}
    monkeypatch.setattr(V, "post_json", fake_post)
    n, titles = V.probe(Company(name="X", ats="workday", slug="x",
                                workday_host="x.wd5.myworkdayjobs.com", workday_path="Ext"))
    assert (n, titles) == (57, ["A", "B", "C"])
    assert calls == [("https://x.wd5.myworkdayjobs.com/wday/cxs/x/Ext/jobs",
                      {"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": ""})]


def test_other_ats_probe_uses_adapter(monkeypatch):
    monkeypatch.setattr(V, "fetch_jobs", lambda c: [Job(company="G", title=f"T{i}", url="u") for i in range(5)])
    assert V.probe(Company(name="G", ats="greenhouse", slug="g")) == (5, ["T0", "T1", "T2"])


def test_main_never_fails_workflow(monkeypatch, capsys):
    monkeypatch.setattr(V, "probe", lambda c: (_ for _ in ()).throw(RuntimeError("HTTP 404")))
    monkeypatch.setattr(sys, "argv", ["v", "--candidates"])
    assert V.main() == 0
    assert "FAIL" in capsys.readouterr().out
