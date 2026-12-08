import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.adapters import smartrecruiters as SR  # noqa: E402
from src.models import Company  # noqa: E402


def test_country_filter_sent_only_when_set(monkeypatch):
    seen = []
    monkeypatch.setattr(SR, "get_json", lambda url, params=None, **k: seen.append(params) or {"content": []})
    list(SR.fetch(Company(name="Bosch", ats="smartrecruiters", slug="BoschGroup", country="in")))
    list(SR.fetch(Company(name="X", ats="smartrecruiters", slug="x")))
    assert seen[0]["country"] == "in" and "country" not in seen[1]
