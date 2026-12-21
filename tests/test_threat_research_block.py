"""Owner, 2026-12-21: reject threat research / threat intel / malware research titles
(variants included). Threat Hunter, SOC Analyst, Detection Engineer and Incident Response
Analyst must keep passing."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.matcher import MatchConfig, Matcher  # noqa: E402
from src.models import Job  # noqa: E402

CFG = MatchConfig(keywords=["security engineer", "SOC analyst", "security analyst"],
                  product_keywords=["ZIA", "ZPA", "UVM"], max_experience_years=3)
DESC = "ZIA and ZPA experience. 1-3 years of experience."


def job(title):
    return Job(company="X", title=title, url="https://x/1", location="Bengaluru, India",
               description=DESC)


@pytest.mark.parametrize("title", [
    "Threat Researcher",
    "Senior Threat Researcher",
    "Sr. Threat Researchers",
    "Threat Research Engineer",
    "Threat Research Scientist",
    "Cyber Threat Intelligence Analyst",
    "Threat Intelligence Analyst",
    "Threat Intel Analyst",
    "Cyber Threat-Intelligence Analyst",
    "Malware Researcher",
    "Malware Analyst",
    "Malware Engineer",
    "Malware Reverse Engineer",
])
def test_threat_research_titles_rejected(title):
    m = Matcher(CFG)
    assert m.rejection_reason(job(title)), title
    assert m.evaluate(job(title)) is False, title


@pytest.mark.parametrize("title", [
    "Threat Hunter",
    "SOC Analyst",
    "Detection Engineer",
    "Incident Response Analyst",
    "Threat Detection Engineer",
    "Security Analyst",
])
def test_kept_titles_still_pass(title):
    m = Matcher(CFG)
    assert m.rejection_reason(job(title)) == "", title
    assert m.evaluate(job(title)) is True, title


@pytest.mark.parametrize("title", ["Anti-Malware Engineer", "Anti-Malware Analyst"])
def test_anti_malware_not_rejected_by_title_rule(title):
    # Product engineering, not malware research: the new rule must not reject it.
    # (Whether it is sent is decided by the keyword rules, unchanged.)
    assert Matcher(CFG).rejection_reason(job(title)) == "", title


def test_zia_zpa_keywords_present_once():
    import yaml
    s = yaml.safe_load((Path(__file__).resolve().parent.parent / "config" / "settings.yaml").read_text("utf-8"))
    codes = s["profiles"]["cybersecurity"]["product_keywords"]
    assert codes.count("ZIA") == 1 and codes.count("ZPA") == 1
