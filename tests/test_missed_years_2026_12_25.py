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
