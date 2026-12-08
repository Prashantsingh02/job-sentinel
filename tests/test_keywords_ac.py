"""Keyword set A + C (2026-12-09): titles that must now match, and ones that must not."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import yaml  # noqa: E402
from src.matcher import MatchConfig, Matcher  # noqa: E402
from src.models import Job  # noqa: E402

P = yaml.safe_load((Path(__file__).resolve().parents[1] / "config" / "settings.yaml").read_text("utf-8"))["profiles"]["cybersecurity"]
M = Matcher(MatchConfig(keywords=P["keywords"], product_keywords=P["product_keywords"], max_experience_years=3))


def ok(title, desc="1-3 years of experience required.", loc="Bengaluru, India"):
    return M.evaluate(Job(company="X", title=title, url="u", location=loc, description=desc))


def test_new_titles_match():
    for t in ["Information Security Analyst", "Cyber Security Analyst", "Cybersecurity Engineer", "Cyber-Security Specialist",
              "Security Architect", "Cloud Security Engineer", "Application Security Engineer", "AppSec Engineer",
              "InfoSec Analyst", "Security Operations Analyst", "Network Security Administrator",
              "Zero Trust Engineer", "Firewall Engineer", "ZTNA Engineer", "CASB Specialist", "DLP Analyst"]:
        assert ok(t), t


def test_still_rejected():
    assert not ok("Proxy Voting Analyst")                       # "proxy" alone is not a keyword
    assert not ok("Penetration Tester")                          # B not added
    assert not ok("Technical Support Engineer")                  # D not added (no security keyword)
    assert not ok("Director, Information Security")              # excluded title
    assert not ok("Information Security Analyst", loc="Austin, TX")   # location policy
    assert not ok("Security Architect", desc="Minimum 8 years of experience required.")  # experience


def test_body_needs_security_title():
    # boilerplate "information security policies" in a non-security job must not match
    assert not ok("Financial Analyst", desc="Follow information security policies. 1 year of experience required.")
