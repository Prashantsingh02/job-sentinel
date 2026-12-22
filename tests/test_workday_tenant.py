"""Workday boards whose tenant differs from the host's first part (Ribbon, 2026-12-22: host
vhr-genband.wd1.myworkdayjobs.com, tenant vhr_genband). Optional `workday_tenant` in the config."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import scripts.validate_companies as V  # noqa: E402
from src.adapters import workday as W  # noqa: E402
from src.models import Company  # noqa: E402

RIBBON = dict(name="Ribbon", ats="workday", slug="vhr-genband",
              workday_host="vhr-genband.wd1.myworkdayjobs.com", workday_path="ribboncareers")


def test_tenant_override_used_by_reader():
    assert W._endpoint(Company(**RIBBON, workday_tenant="vhr_genband")) == \
        ("vhr-genband.wd1.myworkdayjobs.com", "vhr_genband", "ribboncareers")


def test_default_tenant_unchanged():
    assert W._endpoint(Company(**RIBBON))[1] == "vhr-genband"


def test_validate_probe_uses_override(monkeypatch):
    calls = []
    monkeypatch.setattr(V, "post_json", lambda url, body, **kw: calls.append(url) or {"total": 7, "jobPostings": []})
    V.probe(Company(**RIBBON, workday_tenant="vhr_genband"))
    assert calls == ["https://vhr-genband.wd1.myworkdayjobs.com/wday/cxs/vhr_genband/ribboncareers/jobs"]


def test_config_loaders_pass_the_field(tmp_path):
    p = tmp_path / "c.yaml"
    p.write_text("companies:\n  - name: Ribbon\n    ats: workday\n    slug: vhr-genband\n"
                 "    workday_host: vhr-genband.wd1.myworkdayjobs.com\n    workday_path: ribboncareers\n"
                 "    workday_tenant: vhr_genband\n", "utf-8")
    assert V._load(p, only_enabled=False)[0].workday_tenant == "vhr_genband"


def test_main_loader_passes_the_field(tmp_path, monkeypatch):
    import src.main as M
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "companies.yaml").write_text(
        "companies:\n  - name: Ribbon\n    ats: workday\n    slug: vhr-genband\n"
        "    workday_host: vhr-genband.wd1.myworkdayjobs.com\n    workday_path: ribboncareers\n"
        "    workday_tenant: vhr_genband\n", "utf-8")
    monkeypatch.setattr(M, "ROOT", tmp_path)
    assert M.load_companies()[0].workday_tenant == "vhr_genband"
