"""Owner, 2026-12-22: skip any job that requires a US security clearance (it needs US
citizenship), at every company and location, whether the title or the description says so."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.matcher import MatchConfig, Matcher  # noqa: E402
from src.models import Job  # noqa: E402

CFG = MatchConfig(keywords=["security engineer", "SOC analyst"], product_keywords=["ZIA"],
                  max_experience_years=3)
BASE = "ZIA experience. 1-3 years of experience. "


def job(title="Security Engineer", desc="", loc="Bengaluru, India"):
    return Job(company="X", title=title, url="https://x/1", location=loc, description=BASE + desc)


@pytest.mark.parametrize("desc", [
    "Active TS/SCI clearance required.",
    "Must hold a Top Secret clearance.",
    "Candidates must have a Secret clearance.",
    "U.S. security clearance required.",
    "US security clearance is mandatory.",
    "Ability to obtain a DoD security clearance.",
    "United States government security clearance required.",
    "Must hold a Federal security clearance.",
    "Security Clearance Required: Top Secret/SCI",
    "Clearance Level: Secret",
    "Must hold an active TS clearance.",
    "Secret-level clearance required.",
    "Department of Defense (DoD) security clearance required.",
    "Ability to obtain a security clearance from the U.S. government.",
    "We are not a startup, TS/SCI clearance is required.",
    # required clearance + some OTHER skill preferred in the same sentence: still skipped
    "Active TS/SCI clearance required, AWS experience a plus.",
    "TS/SCI clearance required with sign-on bonus available.",
    "Secret clearance required and Splunk certification preferred.",
    "Must hold a U.S. security clearance (preferred: TS/SCI).",
    "Candidates must have an active U.S. Secret clearance (Top Secret preferred).",
])
def test_india_job_needing_us_clearance_is_skipped(desc):
    assert Matcher(CFG).evaluate(job(desc=desc)) is False, desc


def test_clearance_in_title_is_skipped():
    assert Matcher(CFG).evaluate(job(title="SOC Analyst (TS/SCI)")) is False


@pytest.mark.parametrize("desc", [
    "",
    "This role does not require a U.S. security clearance.",
    "No US security clearance needed.",
    "Subject to security clearance by Government of India.",   # not a US clearance
    "Contact us. Security clearance by MHA applies.",          # 'us' here is not U.S.
    "Work on top secret projects for our product team.",
    "Secret Clearance not required.",
    "US customs clearance experience.",
    # 'preferred' clearances are kept until the owner decides (2026-12-22)
    "Federal clearance preferred.",
    "US security clearance is a plus.",
    "Not mandatory but advantageous: Secret clearance.",
])
def test_jobs_without_a_us_clearance_requirement_still_pass(desc):
    assert Matcher(CFG).evaluate(job(desc=desc)) is True, desc


def test_remote_non_india_rule_unchanged():
    # Older rule: any "security clearance" rejects a non-India remote job. Still true.
    assert Matcher(CFG).evaluate(job(desc="Active security clearance required.", loc="Remote")) is False
