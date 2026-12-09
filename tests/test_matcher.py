"""Tests for the highest-risk logic: exclusions, keywords, location policy, experience.

Rules: shared/REQUIREMENTS.md. Many cases below are REAL jobs the old bot sent
(from tracker.xlsx, 2026-07-06) that should never have been sent.

Run: python -m pytest tests/ -v
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.matcher import MatchConfig, Matcher, experience_check, location_ok  # noqa: E402
from src.models import Job  # noqa: E402

# Mirrors config/settings.yaml (cybersecurity profile)
CFG = MatchConfig(keywords=["security engineer"], product_keywords=["ZIA", "ZPA", "UVM"],
                  max_experience_years=3)


def make(title="Security Engineer", loc="Bengaluru, India", desc="ZIA experience. 1-3 years of experience.",
         company="X", remote=False):
    return Job(company=company, title=title, url="https://x/1", location=loc, description=desc, remote=remote)


def keep(job):
    return Matcher(CFG).evaluate(job)


# ------------------------------------------------------------- exclusions ---
@pytest.mark.parametrize("title", [
    "VP of Product Security",                       # GitLab, real
    "Regional Vice President Sales, Federal Civilian",  # Wiz, real
    "Director, Security Engineering",
    "Head of Security Engineering",
    "Principal Security Engineer",
    "Enterprise Account Executive",                 # Wiz, real
    "Business Development Representative",          # Wiz, real
    "Security Sales Engineer",                      # Datadog, real
    "AVP, Energy & Utilities Industry GTM",         # ServiceNow, real
    "Chief Information Security Officer",
])
def test_excluded_titles(title):
    assert keep(make(title=title)) is False


def test_salesforce_not_mistaken_for_sales():
    assert keep(make(title="Salesforce Security Engineer")) is True


def test_zscaler_excluded():
    assert keep(make(company="Zscaler", title="ZIA Security Engineer")) is False


# --------------------------------------------------------------- keywords ---
def test_product_code_in_title():
    j = make(title="ZPA Support Engineer", desc="1-2 years of experience.")
    assert keep(j) is True and "ZPA" in j.matched_keywords


def test_product_code_in_description_with_technical_title():
    j = make(title="Implementation Engineer", desc="Deploy Zscaler ZIA and ZPA. 2 years of experience.")
    assert keep(j) is True and {"ZIA", "ZPA"} <= set(j.matched_keywords)


def test_product_code_in_description_non_technical_title_dropped():
    j = make(title="Marketing Content Writer", desc="Write about ZIA and ZPA.")
    assert keep(j) is False


def test_phrase_in_description_needs_security_title():
    # A non-security job that just mentions "security engineers" in boilerplate.
    j = make(title="Software Engineer II - Full Stack", desc="Partner with security engineers. 2 years experience.")
    assert keep(j) is False


def test_phrase_in_description_with_security_title():
    j = make(title="Cloud Security Analyst", desc="Work as a security engineer on our SOC. 2 years of experience.")
    assert keep(j) is True


def test_short_keyword_no_substring_match():
    # "zia" inside another word must not match
    j = make(title="Engineer", desc="Ziadeh Corp internal tools. 1 year of experience.")
    assert keep(j) is False


def test_hyphen_variant():
    assert keep(make(title="Security-Engineer I")) is True


# --------------------------------------------------------------- location ---
@pytest.mark.parametrize("loc", [
    "Pune, Maharashtra, India",
    "Bangalore, India Office, Bangalore, India",
    "Remote - India",
    "Hybrid - Gurugram",
    "Mohali, Punjab",
])
def test_india_ok(loc):
    ok, _ = location_ok(make(loc=loc))
    assert ok


@pytest.mark.parametrize("loc", [
    "Remote - Worldwide",
    "Remote (Global)",
    "Remote - APAC",
    "Anywhere",
])
def test_remote_global_ok(loc):
    ok, note = location_ok(make(loc=loc))
    assert ok and "global" in note


def test_remote_no_region_kept_but_flagged():
    ok, note = location_ok(make(loc="Remote"))
    assert ok and "unclear" in note


@pytest.mark.parametrize("loc", [
    # all REAL locations the old bot accepted
    "USA - Remote, US - Remote",
    "USA - Remote, Remote - USA",
    "Remote, U.S., Remote",
    "Remote - USA",
    "Distributed, Remote US",
    "Distributed, Calgary, AB",
    "Distributed, Denver, CO",
    "Remote - Sweden, Sweden",
    "South Korea, Remote - South Korea",
    "Vienna, Austria - Remote, Austria - Remote",
    "US, US - Remote",
    "Remote, US",
    "San Francisco Bay Area, USA - Remote",
    "Remote - Florida, Remote - Massachusetts, Remote - New York",
    # classic ones
    "Remote - US only",
    "Remote (EMEA)",
    "Remote - Singapore",
])
def test_remote_region_locked_rejected(loc):
    ok, _ = location_ok(make(loc=loc))
    assert not ok, loc


def test_description_remote_does_not_make_job_remote():
    # REAL pattern: Datadog New York job whose description mentions remote work
    j = make(loc="New York, New York, USA", desc="This role can be remote or in office.")
    ok, _ = location_ok(j)
    assert not ok


def test_onsite_abroad_rejected():
    ok, _ = location_ok(make(loc="London, United Kingdom"))
    assert not ok


def test_remote_with_us_work_authorization_rejected():
    j = make(loc="Remote", desc="Candidates must be authorized to work in the United States.")
    ok, _ = location_ok(j)
    assert not ok


def test_remote_with_clearance_rejected():
    j = make(loc="Remote", desc="Active security clearance required.")
    ok, _ = location_ok(j)
    assert not ok


def test_ats_remote_flag_with_us_city_rejected():
    ok, _ = location_ok(make(loc="Austin, TX", remote=True))
    assert not ok


# ------------------------------------------------------------- experience ---
def test_range_within_cap():
    ok, note = experience_check(make(desc="Requires 2-4 years of experience in SOC."), 3)
    assert ok and "2" in note


def test_range_over_cap():
    ok, _ = experience_check(make(desc="Requires 4-6 years of experience."), 3)
    assert not ok


def test_plus_over_cap():
    ok, _ = experience_check(make(desc="8+ years of security architecture experience required."), 3)
    assert not ok


def test_minimum_phrase():
    ok, _ = experience_check(make(desc="Minimum of 5 years in network security."), 3)
    assert not ok


def test_main_requirement_beats_small_skill_number():
    # The OLD bot took min() and kept this. The real bar is 6 years.
    desc = "6+ years of experience in security engineering. 2+ years of experience with Python."
    ok, note = experience_check(make(desc=desc), 3)
    assert not ok and "6" in note


def test_preferred_sentence_ignored():
    desc = "2+ years of experience required. Preferred: 7+ years leading teams."
    ok, note = experience_check(make(desc=desc), 3)
    assert ok and "2" in note


def test_company_history_numbers_ignored():
    desc = "For 20+ years we've protected the world's largest brands. 1-2 years of experience in IT."
    ok, note = experience_check(make(desc=desc), 3)
    assert ok and "1" in note


def test_unspecified_kept():
    ok, note = experience_check(make(desc="We want passionate security folks."), 3)
    assert ok and "unspecified" in note


def test_unspecified_senior_title_flagged():
    ok, note = experience_check(make(title="Senior Security Engineer", desc="Join us."), 3)
    assert ok and "senior" in note


def test_html_list_items_are_separate_sentences():
    j = make(desc="<ul><li>3+ years of experience in security</li><li>Nice to have: 8+ years</li></ul>")
    assert keep(j) is True and "3" in j.experience_note


# ------------------------------------------------------------ full pipeline ---
def test_remote_ranked_above_onsite():
    m = Matcher(CFG)
    onsite = make(title="Security Engineer", loc="Pune, India")
    remote = make(title="Security Engineer", loc="Remote - Worldwide")
    assert m.evaluate(onsite) and m.evaluate(remote)
    assert remote.score > onsite.score


def test_full_match_pipeline():
    j = make(title="ZPA Cloud Security Engineer", loc="Hyderabad, India",
             desc="<p>Work on <b>ZPA</b> and ZIA.</p><p>2 to 3 yrs experience.</p>")
    assert keep(j) is True
    assert {"ZPA", "ZIA", "security engineer"} <= set(j.matched_keywords)


def test_no_keywords_dropped():
    assert keep(make(title="Product Designer", desc="Figma. 2 years experience.")) is False


# ------------------------------------------- keyword expansion 2026-12-08 ---
CFG2 = MatchConfig(
    keywords=["security engineer", "vulnerability management", "exposure management",
              "vulnerability analyst", "SASE", "Security Service Edge", "SOC analyst"],
    product_keywords=["ZIA", "ZPA", "UVM"], max_experience_years=3)


def keep2(job):
    return Matcher(CFG2).evaluate(job)


@pytest.mark.parametrize("title", [
    "Solutions Engineer", "Senior Solutions Engineer - Arizona",   # Cloudflare, real
    "Security Solutions Engineer", "Solution Engineer, APAC",
])
def test_solutions_engineer_blocked(title):
    assert keep2(make(title=title)) is False


@pytest.mark.parametrize("title", [
    "Vulnerability Management Analyst", "Exposure Management Engineer",
    "Vulnerability Analyst I", "SASE Engineer", "SOC Analyst L1",
    "Security Service Edge Specialist",
])
def test_new_keywords_in_title(title):
    j = make(title=title, desc="1-2 years of experience.")
    assert keep2(j) is True, title


def test_bare_sse_title_not_matched():
    j = make(title="SSE - Backend (Java)", desc="Build microservices. 2 years of experience.")
    assert keep2(j) is False


def test_sase_in_boilerplate_with_software_title_dropped():
    j = make(title="Software Engineer", desc="We are the leading SASE company. 2 years of experience.")
    assert keep2(j) is False


def test_vm_phrase_in_description_with_security_title_kept():
    j = make(title="Cyber Security Analyst", desc="Own vulnerability management across endpoints. 2 years of experience.")
    assert keep2(j) is True and "vulnerability management" in j.matched_keywords


# ------------------------- Gemini review REVIEW-001 (2026-12-08), all confirmed ---
def test_g1_sse_title_with_security_words_in_description_dropped():
    j = make(title="SSE - Backend (Java)",
             desc="Work closely with security engineer teams on our SASE platform. 2 years of experience.")
    assert keep2(j) is False


@pytest.mark.parametrize("loc", ["Remote - APAC (Singapore only)", "Remote - US (Global Security Team)"])
def test_g2_global_word_plus_named_country_rejected(loc):
    ok, _ = location_ok(make(loc=loc))
    assert not ok


@pytest.mark.parametrize("title", ["Security Engineer (US Only)", "SOC Analyst - EMEA",
                                   "Security Engineer, Canada", "SOC Analyst (UK)"])
def test_g3_region_lock_in_title_rejected(title):
    ok, _ = location_ok(make(title=title, loc="Remote"))
    assert not ok


def test_g3_english_word_us_in_title_not_a_region():
    ok, _ = location_ok(make(title="Join us: Security Engineer", loc="Remote"))
    assert ok


def test_g4_soft_word_later_in_sentence_keeps_requirement():
    ok, note = experience_check(make(desc="Requires 6+ years of cybersecurity experience, ideally with Zscaler ZIA."), 3)
    assert not ok and "6" in note


@pytest.mark.parametrize("desc", ["5+ years preferred in security engineering experience.",
                                  "Experience: 7+ years is a plus."])
def test_g4_number_marked_preferred_is_ignored(desc):
    ok, note = experience_check(make(desc=desc), 3)
    assert ok and "unspecified" in note


@pytest.mark.parametrize("desc", [
    "Must have US work authorization and reside in the United States. 2+ years of experience.",
    "Candidates must be authorized to work in US.",
    "You must be based in Canada.",
    "Must reside in the UK.",
    "Australia work permit required.",
])
def test_g5_more_work_authorization_wording_rejected(desc):
    ok, _ = location_ok(make(loc="Remote", desc=desc))
    assert not ok, desc


def test_g6_india_job_with_ats_remote_flag_is_remote():
    ok, note = location_ok(make(loc="Bengaluru, India", remote=True))
    assert ok and note == "india · remote"


def test_g7_remote_always_ranks_above_onsite_even_with_more_keywords():
    m = Matcher(CFG2)
    onsite = make(title="ZIA ZPA Security Engineer", loc="Pune, India", desc="1-2 years of experience.")
    remote = make(title="Security Engineer", loc="Remote - Worldwide", desc="1-2 years of experience.")
    hybrid = make(title="ZIA ZPA UVM Security Engineer", loc="Hybrid - Pune, India", desc="1-2 years of experience.")
    assert m.evaluate(onsite) and m.evaluate(remote) and m.evaluate(hybrid)
    assert remote.score > hybrid.score > onsite.score


@pytest.mark.parametrize("desc,needs", [
    ("Min. 5 years in vulnerability management.", 5),
    ("Requirements: 5 years in network security.", 5),
    ("At least 4 years working in a SOC.", 4),
])
def test_g8_more_experience_phrasings(desc, needs):
    ok, note = experience_check(make(desc=desc), 3)
    assert not ok and str(needs) in note, (desc, note)


def test_g8_company_history_years_in_business_ignored():
    ok, note = experience_check(make(desc="15 years in business and growing fast. 0-2 years of experience required."), 3)
    assert ok and "0" in note


def test_zero_to_two_years():
    ok, note = experience_check(make(desc="0-2 years of experience."), 3)
    assert ok and "min 0" in note


@pytest.mark.parametrize("title", ["Customer Success Manager", "Strategic Account Manager",
                                   "Distinguished Engineer, Security", "Security Fellow",
                                   "Executive Assistant"])
def test_g9_remaining_excluded_titles(title):
    assert keep2(make(title=title)) is False


def test_macquarie_executive_is_a_grade_not_leadership():
    from src.matcher import Matcher
    m = Matcher.__new__(Matcher)
    import src.matcher as M
    m.excluded_companies = ["zscaler"]
    m.title_excludes = [__import__("re").compile(p, __import__("re").I) for p in M.DEFAULT_EXCLUDE_TITLE_PATTERNS]
    j = lambda c, t: Job(company=c, title=t, url="u", location="Gurugram")
    assert m.rejection_reason(j("Macquarie", "Executive | Application Security Engineer")) == ""
    assert m.rejection_reason(j("Macquarie", "Executive/AM - Cyber Security Engineer")) == ""
    assert m.rejection_reason(j("Macquarie", "Executive Director, Cyber")) != ""
    assert m.rejection_reason(j("Macquarie", "Account Executive")) != ""      # sales rule still applies
    assert m.rejection_reason(j("Visa", "Executive | Application Security Engineer")) != ""


def test_uvm_in_chip_design_is_not_zscaler_uvm():
    # REAL 2026-12-09: Google "Silicon Engineering Intern, PhD" was sent because its description says UVM
    m = Matcher(CFG)
    chip = Job(company="Google", title="Silicon Engineering Intern, PhD", url="u", location="Bengaluru, India",
               description="Write testbenches in SystemVerilog using UVM. 1-3 years of experience.")
    assert m.evaluate(chip) is False
    vm = Job(company="X", title="Platform Engineer", url="u", location="Bengaluru, India",
             description="Run our UVM (unified vulnerability management) rollout. 1-3 years of experience.")
    assert m.evaluate(vm) is True
    titled = Job(company="X", title="UVM Engineer", url="u", location="Bengaluru, India",
                 description="1-3 years of experience.")
    assert m.evaluate(titled) is True          # in the title it always counts
