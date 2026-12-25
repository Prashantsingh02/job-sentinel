"""Owner, 2026-12-25: "Accept MDR titles" (asked: always accept "MDR Analyst" titles)."""
import pytest

from src.adapters import smartrecruiters
from src.adapters.workday import worth_detail_fetch
from src.main import load_settings
from src.matcher import Matcher
from src.models import Company, Job

M = Matcher(load_settings(None)[0])


def ok(title, desc="0-3 years of experience required.", loc="India"):
    return M.evaluate(Job("X", title, "u", location=loc, description=desc))


@pytest.mark.parametrize("title", ["MDR Analyst - L1", "MDR Analyst L2", "Senior MDR Analyst", "MDR-Analyst"])
def test_mdr_analyst_titles_match(title):
    assert ok(title)


def test_page_is_opened():
    assert worth_detail_fetch("MDR Analyst L2", "Bengaluru, India")   # Workday, Oracle, SuccessFactors, Avature, sitemap


def test_smartrecruiters_keeps_it_in_any_city(monkeypatch):
    posting = {"id": "1", "name": "MDR Analyst", "location": {"city": "Kochi", "country": "in"}}
    monkeypatch.setattr(smartrecruiters, "get_json", lambda url, params=None, **k:
                        ({"content": [posting] if not params["offset"] else []} if params else {}))
    assert [j.title for j in smartrecruiters.fetch(Company("X", "smartrecruiters", "x"))] == ["MDR Analyst"]


@pytest.mark.parametrize("title", ["MDR Regulatory Affairs Specialist", "EU MDR Project Engineer", "Data Analyst - MDR/IVDR"])
def test_medical_device_regulation_titles_do_not_match(title):
    assert not ok(title) and not worth_detail_fetch(title, "Bengaluru, India")


def test_title_only():
    assert not ok("Security Program Coordinator", desc="Work with an MDR analyst. 1 year of experience required.")


def test_other_rules_still_apply():
    assert not ok("MDR Analyst", loc="Krakow, Poland")
    assert not ok("MDR Analyst", desc="Minimum 5 years of experience required.")
    assert not ok("Manager, MDR Analyst Team")
