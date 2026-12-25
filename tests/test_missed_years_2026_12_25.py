"""Two gaps that let jobs asking for too much experience through (owner, 2026-12-25: "Fix both gaps").
Texts are from the live postings of that day."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.adapters import greenhouse  # noqa: E402
from src.main import load_settings  # noqa: E402
from src.matcher import Matcher, clean_text, experience_check  # noqa: E402
from src.models import Company, Job  # noqa: E402


def years(text):
    return experience_check(Job(company="X", title="Security Engineer", url="u", description=clean_text(text)), 3)


# ---- 1. Greenhouse sends its HTML escaped ----
def test_greenhouse_bullets_that_start_with_the_years(monkeypatch):
    content = ("&lt;h3&gt;What we&#39;re looking for:&lt;/h3&gt;\n&lt;ul&gt;\n&lt;li&gt;6+ years in Information Security&lt;/li&gt;\n"
               "&lt;li&gt;Cloud &amp;amp; AI security&lt;/li&gt;&lt;/ul&gt;")
    monkeypatch.setattr(greenhouse, "get_json", lambda *a, **k: {"jobs": [
        {"id": 1, "title": "Security Engineer III", "absolute_url": "u", "location": {"name": "Bangalore"}, "content": content}]})
    job, = greenhouse.fetch(Company("Suki", "greenhouse", "suki"))
    assert not Matcher(load_settings(None)[0]).evaluate(job)
    assert job.experience_note == "needs 6+ yrs"
    assert "<" not in job.description and "Cloud & AI security" in job.description


# ---- 2. the total counts, not only the relevant part ----
@pytest.mark.parametrize("text,note", [
    ("Overall experience of 6 years and minimum 3 years of relevant work experience.", "needs 6+ yrs"),        # FedEx
    ("6 years of total experience with at least 3 years in security.", "needs 6+ yrs"),
    ("Total work experience: 5 years, minimum 2 years in a SOC.", "needs 5+ yrs"),
    ("Overall experience of 2 to 6 years, minimum 2 years in security.", "min 2 yrs"),                          # a range: its lower end
    ("Total experience of 3 years, minimum 1 year in security.", "min 3 yrs"),
    ("Minimum 3 years of relevant work experience.", "min 3 yrs"),
    ("6 years overall, minimum 3 years relevant experience", "needs 6+ yrs"),
    ("Overall 6 years, minimum 3 relevant", "needs 6+ yrs"),
    ("Total 6 years of experience with minimum 3 years in security", "needs 6+ yrs"),
    ("Total experience required 6 years, minimum 3 years relevant", "needs 6+ yrs"),
    ("Total Experience (in years): 6 years, minimum 3 years relevant", "needs 6+ yrs"),
    ("Minimum 2 years and maximum 6 years of total experience", "min 2 yrs"),
    ("2 yrs - 6 yrs total experience", "min 2 yrs"),
    ("1+ years to 5 years of total experience", "min 1 yrs"),
    ("Total experience 0-3 years", "min 0 yrs"),
    ("You will join a team with overall experience of 12 years.", "unspecified"),
    ("Our team has a total experience of 15 years.", "unspecified"),
    ("Team player with total experience of 8 years, minimum 3 years in security", "needs 8+ yrs"),
    ("Bachelor degree (4 years total) required and 2 years experience", "min 2 yrs"),
    ("Total 4 years degree required, 2 years experience", "min 2 yrs"),
    ("Graduate with overall 6 years, minimum 3 relevant", "needs 6+ yrs"),
    ("Bachelor's degree and total 6 years, minimum 3 years relevant", "needs 6+ yrs"),
    ("Overall 10+ years of proven mastery of manual testing. Requirement: minimum 2+ years of experience in Zuora", "needs 10+ yrs"),   # Pure Storage
])
def test_overall_experience_counts(text, note):
    assert years(text)[1] == note


# ---- headings that clean text now shows on their own line ----
@pytest.mark.parametrize("text,note", [
    # SonicWall: "Education & Experience" ends the "nice to have" part before it
    ("<p><b>Nice to have</b></p><ul><li>Fuzz testing</li></ul><p><b>Education &amp; Experience</b></p>"
     "<p>At least 8 years of related experience with a Bachelor's degree.</p>", "needs 8+ yrs"),
    # Cloudflare: a heading with a note in brackets ends "About Us"
    ("<h2>About Us</h2><p>We help build a better Internet.</p><h2>Role Requirements (Must-Have Skills)</h2>"
     "<ul><li>A minimum of 2-5 years of relevant hands-on experience in a SOC.</li></ul>", "min 2 yrs"),
])
def test_headings_that_were_not_recognised(text, note):
    assert years(text)[1] == note


ABOUT = "<h2>About Us</h2><p>We protect people.</p>"


@pytest.mark.parametrize("text,note", [
    # SentinelOne: headings the bot does not know, below "About Us"
    (ABOUT + "<h2>What Skills and Knowledge Will You Bring?</h2><p>Ideal candidates will have:</p><ul><li>At least 5 years experience in cyber security</li></ul>", "needs 5+ yrs"),
    (ABOUT + "<h2>What You Bring to the Table</h2><ul><li>6+ years of experience in security</li></ul>", "needs 6+ yrs"),
    (ABOUT + "<h2>What you\u2019ll need</h2><ul><li>6+ years in security</li></ul>", "needs 6+ yrs"),
    ("<h2>Benefits</h2><ul><li>Health insurance</li><li>Sabbatical after 5 years of working here</li></ul>", "unspecified"),
    # a note in brackets decides what the heading means
    ("<p>Requirements:</p><p>Minimum 2 years in security</p><p>Qualifications (Preferred):</p><ul><li>6+ years in Splunk</li></ul>", "min 2 yrs"),
    ("<p>Requirements:</p><p>Minimum 2 years in security</p><p>Skills (Nice to have):</p><ul><li>6+ years in Splunk</li></ul>", "min 2 yrs"),
    ("<p>Requirements (no additional certifications required):</p><ul><li>5+ years in security</li></ul>", "needs 5+ yrs"),
    ("<p>Minimum Qualifications (degree optional):</p><ul><li>5+ years in security</li></ul>", "needs 5+ yrs"),
    # Semgrep: "WHAT YOU'LL DO", then a heading the bot does not know, then dashes
    ("<p>WHAT YOU\u2019LL DO</p><p>Help customers.</p><p>WHAT YOU HAVE</p><p>- 8+ years in solutions architecture</p>", "needs 8+ yrs"),
    ("<p>Preferred Qualifications</p><p>Technical Skills</p><ul><li>5+ years in Splunk</li></ul>", "unspecified (5+ yrs preferred)"),
])
def test_requirements_are_not_hidden_or_invented_by_headings(text, note):
    assert years(text)[1] == note


@pytest.mark.parametrize("text,note", [
    # words like "company" or "history" in a requirement are not about the employer (owner, 2026-12-25)
    ("<p>What we're looking for</p><p>- 5+ years\u2019 experience in incident response within a technology company</p>", "needs 5+ yrs"),      # Airwallex
    ("<p>8+ years of professional development experience, with a demonstrated history of technical leadership.</p>", "needs 8+ yrs"),       # Okta
    ("<p>Engineering depth: 6+ years in software or security engineering.</p>", "needs 6+ yrs"),                                            # Komodo Health
    ("<p>Requirements</p><p>Experience in the US market with customers, 5+ years</p>", "needs 5+ yrs"),
    # the employer about itself still never counts
    ("<p>With over 15 years of experience in cybersecurity, Contoso is a market leader.</p>", "unspecified"),
    ("<p>Requirements</p><p>We have 15+ years of experience in security.</p>", "unspecified"),
    ("<p>15+ years in business, trusted by banks.</p>", "unspecified"),
    ("<p>15+ years in the market, trusted by customers worldwide.</p>", "unspecified"),
    ("<p>About the role</p><p>Contoso is a global leader with 15 years of experience in cyber security.</p><p>Requirements</p><p>2+ years in SOC</p>", "min 2 yrs"),
    ("<p>About the role</p><p>The firm has 12 years of experience serving clients.</p><p>Requirements</p><p>2+ years in SOC</p>", "min 2 yrs"),
    ("<p>10+ years of experience and we are still growing.</p>", "unspecified"),
])
def test_employer_words_in_a_requirement(text, note):
    assert years(text)[1] == note
