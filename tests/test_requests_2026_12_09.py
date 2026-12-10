"""Tests for Rajat's requests of 2026-12-09.

1. Companies whose board finds no jobs for 6+ runs are reported (digest "Company health" sheet).
2. "Experience unspecified": the job page is read when the board gave too little text.
3. Pentesting jobs are not sent.
4. Senior titles that state no experience (Schneider "Security Domain Leader GSC International")
   are not sent.
5. A role already sent is not sent again under a new job id / in another city.
Plus: Macquarie (Avature) location text and date, the UVM chip-design collision.
"""
import datetime
import json
import sys
from pathlib import Path

import openpyxl
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src import dedupe, digest, enrich, health  # noqa: E402
from src import main as MAIN  # noqa: E402
from src import matcher as M  # noqa: E402
from src.adapters import avature, listed_count, note_listed  # noqa: E402
from src.models import Company, Job  # noqa: E402
from tests.test_main_flow import J as FlowJob, env  # noqa: E402,F401

LONG_NO_YEARS = ("You will monitor alerts, triage incidents and tune detections across our SIEM. "
                 "You will work with engineering teams on cloud security. ") * 6


@pytest.fixture(scope="module")
def matcher():
    cfg, _ = MAIN.load_settings(None)
    return M.Matcher(cfg)


def job(title, desc=LONG_NO_YEARS, company="Acme", loc="Bengaluru, India", **kw):
    return Job(company=company, title=title, url=kw.pop("url", "https://x.test/j/1"), location=loc,
               description=desc, source_id=kw.pop("source_id", "1"), **kw)


# ---- 3. pentesting ---------------------------------------------------------------------------

@pytest.mark.parametrize("title", [
    "Security Validation (Audit & Pentest) Specialist",
    "Penetration Tester",
    "Senior Penetration Testing Engineer",
    "Pen-Test Consultant",
    "Ethical Hacker",
    "Red Team Operator",
    "Offensive Security Engineer",
    "VAPT Analyst",
    "Bug Bounty Triage Analyst",
])
def test_pentest_titles_are_not_sent(matcher, title):
    j = job(title, desc="2 years of experience in security testing. " + LONG_NO_YEARS)
    assert not matcher.evaluate(j)
    assert "excluded title" in matcher.rejection_reason(j)


@pytest.mark.parametrize("title", ["SOC Analyst", "Cloud Security Engineer", "Vulnerability Management Analyst",
                                   "Application Security Engineer"])
def test_defensive_titles_still_sent(matcher, title):
    assert matcher.evaluate(job(title, desc="1-3 years of experience. " + LONG_NO_YEARS))


# ---- 4. senior titles ------------------------------------------------------------------------

@pytest.mark.parametrize("title", [
    "Security Domain Leader GSC International",
    "Senior/Lead, ERP Security Analyst",
    "Cyber Security Expert",
    "Security Engineering Lead",
    "Staff Security Engineer",
])
def test_senior_title_without_stated_experience_is_kept_and_tagged(matcher, title):
    # Owner rule (2026-12-10): keep these (some Staff/Senior roles ask only 1-2 years) and tag them.
    j = job(title)
    assert matcher.evaluate(j)
    assert j.experience_note == "unspecified (senior-sounding title — verify)"


@pytest.mark.parametrize("title", [
    "Sr. Manager Cybersecurity / Smart Factory",
    "Security Engineering Manager",
    "Manager | Application Security Engineer",
    "Managers - SOC",
    "Tech Lead - Cloud Security",
    "Technical Lead, Network Security",
])
def test_manager_and_tech_lead_titles_are_rejected(matcher, title):
    # Owner rule (2026-12-10): not qualified for people-manager or tech-lead roles yet.
    assert not matcher.evaluate(job(title))
    assert "excluded title" in matcher.rejection_reason(job(title))


@pytest.mark.parametrize("title", [
    "Vulnerability Management Analyst",
    "Managed Security Services Engineer",
    "Security Operations Lead",
])
def test_manager_rule_is_whole_word_only(matcher, title):
    assert matcher.rejection_reason(job(title)) == ""


@pytest.mark.parametrize("title", ["Principal Security Architect", "Head of Information Security"])
def test_leadership_titles_stay_excluded(matcher, title):
    assert not matcher.evaluate(job(title)) and "excluded title" in matcher.rejection_reason(job(title))


def test_senior_title_with_fitting_experience_is_still_sent(matcher):
    j = job("Senior Security Analyst", desc="Requirements:\n2-3 years of experience in a SOC.\n" + LONG_NO_YEARS)
    assert matcher.evaluate(j)


def test_plain_title_without_stated_experience_is_still_sent(matcher):
    j = job("Security Engineer")
    assert matcher.evaluate(j) and j.experience_note == "unspecified"


def test_senior_title_with_short_text_waits_for_job_page(matcher):
    j = job("Lead Security Engineer", desc="Join our team.")
    assert matcher.evaluate(j)          # not decided yet: main opens the job page first
    assert M.needs_detail(j)


# ---- UVM: vulnerability management vs chip verification --------------------------------------

def test_uvm_in_chip_verification_text_is_not_a_match(matcher):
    j = job("Lead Verification Engineer",
            desc="Build UVM TestBench components, SystemVerilog assertions and coverage for SoC IP. " * 5)
    assert not matcher.evaluate(j)


def test_product_code_in_text_counts_near_security_words(matcher):
    j = job("Network Engineer", desc="Deploy and operate Zscaler ZIA and ZPA for zero trust access. "
                                     "1-2 years of experience. " + LONG_NO_YEARS)
    assert matcher.evaluate(j)


# ---- 2. job page when the text is too short --------------------------------------------------

def _page(desc, date="2026-12-01", graph=False):
    jp = {"@type": "JobPosting", "title": "x", "description": desc, "datePosted": date}
    data = {"@context": "https://schema.org", "@graph": [{"@type": "Organization"}, jp]} if graph else jp
    return f'<html><script type="application/ld+json">{json.dumps(data)}</script><p>menu</p></html>'


def test_page_posting_reads_json_ld_and_graph():
    for graph in (False, True):
        text, date = enrich.page_posting(_page("<ul><li>5+ years of experience</li></ul>", graph=graph))
        assert "5+ years" in text and date == "2026-12-01"


def test_page_posting_falls_back_to_page_text():
    text, date = enrich.page_posting("<html><script>var x=1</script><div>Minimum 2 years experience</div></html>")
    assert text == "Minimum 2 years experience" and date == ""


def test_add_detail_fills_text_and_missing_date(monkeypatch):
    monkeypatch.setattr(enrich, "get_text", lambda url: _page("Requirements: 8+ years of experience."))
    j = job("Security Engineer", desc="Short teaser.")
    assert enrich.add_detail(j)
    assert "8+ years" in j.description and "Short teaser." in j.description and j.posted_at == "2026-12-01"


def test_add_detail_survives_fetch_error(monkeypatch):
    def boom(url):
        raise enrich.HttpError("HTTP 404 (permanent)")
    monkeypatch.setattr(enrich, "get_text", boom)
    j = job("Security Engineer", desc="Short teaser.")
    assert not enrich.add_detail(j) and j.description == "Short teaser."


def test_main_reads_job_page_and_drops_senior_job(env, monkeypatch):
    feed, sent, run = env
    monkeypatch.setattr(enrich, "get_text", lambda url: _page("Requirements:\n10+ years of experience leading security."))
    feed["jobs"] = [FlowJob(1, title="Security Engineer")]
    feed["jobs"][0].description = "Apply now."
    run()
    assert sent == []                                     # the page said 10+ years


def test_main_reads_job_page_and_sends_fitting_job(env, monkeypatch):
    feed, sent, run = env
    monkeypatch.setattr(enrich, "get_text", lambda url: _page("Requirements:\n1-3 years of experience in a SOC."))
    feed["jobs"] = [FlowJob(1, title="Security Engineer")]
    feed["jobs"][0].description = "Apply now."
    run()
    assert sent == [["Security Engineer"]]


def test_main_keeps_senior_title_when_page_unreadable(env, monkeypatch):
    # Owner rule (2026-12-10): a senior title whose page can't be read is kept and tagged.
    # (The old version of this test used "Security Domain Leader", which matches no keyword,
    # so it never tested the senior rule at all.)
    feed, sent, run = env
    def boom(url):
        raise enrich.HttpError("HTTP 403 (permanent)")
    monkeypatch.setattr(enrich, "get_text", boom)
    feed["jobs"] = [FlowJob(1, title="Senior Security Engineer"), FlowJob(2, title="Security Engineer")]
    for j in feed["jobs"]:
        j.description = "Apply now."
    run()
    assert sorted(sent[0]) == ["Security Engineer", "Senior Security Engineer"]
    recs = [json.loads(x) for x in MAIN.SENT_LOG.read_text("utf-8").splitlines()]
    senior = next(r for r in recs if r["title"] == "Senior Security Engineer")
    assert senior["experience"] == "unspecified (senior-sounding title — verify)"


# ---- 5. same role, new job id / other city ---------------------------------------------------

def test_role_key_ignores_case_and_punctuation():
    assert dedupe.role_key("Schneider Electric", "Sr. Manager Cybersecurity / Smart Factory") == \
        dedupe.role_key("schneider  electric", "SR MANAGER CYBERSECURITY - SMART FACTORY")


def test_same_role_in_three_cities_is_one_alert(env):
    feed, sent, run = env
    feed["jobs"] = [FlowJob(1, title="Security Architect", loc="Mumbai, India"),
                    FlowJob(2, title="Security Architect", loc="Hyderabad, India"),
                    FlowJob(3, title="Security Architect", loc="Bengaluru, India")]
    run()
    assert sent == [["Security Architect"]]
    rec = json.loads(MAIN.SENT_LOG.read_text("utf-8").splitlines()[0])
    assert "Mumbai" in rec["location"] and "Hyderabad" in rec["location"] and "Bengaluru" in rec["location"]
    run()
    assert len(sent) == 1                                  # held-back copies were remembered


def test_reposted_role_with_new_id_is_not_sent_again(env):
    feed, sent, run = env
    feed["jobs"] = [FlowJob(23358, title="SOC Analyst")]
    run()
    feed["jobs"] = [FlowJob(25097, title="SOC Analyst")]
    run()
    assert sent == [["SOC Analyst"]]


def test_role_can_be_sent_again_after_repost_window(tmp_path):
    log = tmp_path / "sent_log.jsonl"
    old = (datetime.date(2026, 12, 9) - datetime.timedelta(days=dedupe.REPOST_DAYS + 1)).isoformat()
    log.write_text(json.dumps({"company": "Acme", "title": "SOC Analyst", "sent_date": old}) + "\n"
                   + "not json\n", "utf-8")
    assert dedupe.recently_sent(log, datetime.date(2026, 12, 9)) == {}
    assert dedupe.recently_sent(log, datetime.date(2026, 12, 9), days=60) == {dedupe.role_key("Acme", "SOC Analyst"): set()}


def test_dedupe_replays_real_history():
    """The real sent log, replayed through dedupe's own functions (owner rule 2026-12-10):
    a repost in the SAME city is held back; a repost with any NEW city is sent."""
    recs = [json.loads(line) for line in (ROOT / "tests" / "fixtures" / "sent_log_2026-12.jsonl").read_text("utf-8").splitlines()]
    sent: dict[str, set[str]] = {}
    held, passed = [], []
    for r in recs:
        j = Job(company=r["company"], title=r["title"], url="u", location=r["location"])
        (held if dedupe.already_sent_here(j, sent) else passed).append((r["company"], r["title"], r["location"]))
        sent.setdefault(dedupe.role_key(r["company"], r["title"]), set()).update(dedupe.city_words(r["location"]))
    held_roles = {(c, t) for c, t, _ in held}
    assert ("Schneider Electric", "Sr. Manager Cybersecurity / Smart Factory") in held_roles   # Hyderabad twice
    assert ("Alstom", "N&T Network Designer") in held_roles                                  # Bangalore twice
    assert ("Oracle", "Oracle Cloud Infrastructure and AI security Architect") in held_roles  # 2nd = subset of 1st
    # Accenture "Security Architect": Bengaluru, then Mumbai (new), then "Hyderabad, Bengaluru" (Hyderabad new)
    assert ("Accenture", "Security Architect", "Mumbai") in passed
    assert ("Accenture", "Security Architect", "Hyderabad, Bengaluru") in passed
    assert not any(c == "Accenture" and t == "Security Architect" for c, t, _ in held)


def test_city_words_ignores_country_and_numbers():
    assert dedupe.city_words("Bangalore, KA, IN, 562122 (India)") == {"bangalore", "ka"}
    assert dedupe.city_words("") == set()


def test_repost_in_a_new_city_is_sent(env):
    feed, sent, run = env
    feed["jobs"] = [FlowJob(1, title="SOC Analyst", loc="Hyderabad, India")]
    run()
    feed["jobs"] = [FlowJob(2, title="SOC Analyst", loc="Pune, India")]        # new id, new city
    run()
    assert sent == [["SOC Analyst"], ["SOC Analyst"]]


def test_repost_adding_a_city_is_sent(env):
    feed, sent, run = env
    feed["jobs"] = [FlowJob(1, title="Security Architect", loc="Bengaluru")]
    run()
    feed["jobs"] = [FlowJob(2, title="Security Architect", loc="Hyderabad, Bengaluru")]
    run()
    assert sent == [["Security Architect"], ["Security Architect"]]


def test_repost_without_location_is_sent(env):
    feed, sent, run = env
    feed["jobs"] = [FlowJob(1, title="SOC Analyst", loc="India")]
    run()
    feed["jobs"] = [FlowJob(2, title="SOC Analyst", loc="India")]               # country only: no city to compare
    run()
    assert sent == [["SOC Analyst"], ["SOC Analyst"]]


def test_city_copies_survive_a_failed_send(env):
    """Copies in other cities are remembered only with the alert listing their city: if that
    alert fails, the next run sends it again with ALL cities."""
    feed, sent, run = env
    feed["jobs"] = [FlowJob(1, title="Security Architect", loc="Mumbai, India"),
                    FlowJob(2, title="Security Architect", loc="Hyderabad, India")]
    feed["tg_down"] = True
    run()
    assert sent == []
    feed["tg_down"] = False
    run()
    assert sent == [["Security Architect"]]
    rec = json.loads(MAIN.SENT_LOG.read_text("utf-8").splitlines()[-1])
    assert "Mumbai" in rec["location"] and "Hyderabad" in rec["location"]


# ---- Macquarie (Avature) rows ----------------------------------------------------------------

def test_avature_macquarie_row_location_and_date():
    loc, posted = avature._tidy_location("ID 23358 Hyderabad Office 18 Aug 2026 Technology - Security View details Apply")
    assert (loc, posted) == ("Hyderabad Office", "2026-08-18")
    assert M.location_ok(job("x", loc=loc))[0]


def test_avature_siemens_row_unchanged():
    assert avature._tidy_location("Pune, Maharashtra, India") == ("Pune, Maharashtra, India", "")


# ---- 1. companies that find nothing ----------------------------------------------------------

def test_listed_count_uses_board_listing_not_filtered_jobs():
    c = Company(name="NVIDIA", ats="workday", slug="x")
    note_listed(c, 40)
    assert listed_count(c, 0) == 40          # 40 listed, none in the PC run window: not "0 postings"
    assert listed_count(c, 0) == 0           # consumed: the next scan starts fresh


def test_report_rows_lists_silent_failing_and_never_seen():
    st = {
        "Quiet": {"consecutive_zero": 6, "last_ok": "2026-12-01 10:00"},
        "Broken": {"consecutive_failures": 3, "last_error": "HTTP 404"},
        "New": {"consecutive_zero": 1, "last_ok": None},
        "Fine": {"consecutive_zero": 0, "last_count": 12, "last_ok": "2026-12-09 10:00"},
        "Dip": {"consecutive_zero": 2, "last_ok": "2026-12-09 10:00"},
    }
    rows = health.report_rows(st)
    assert [r["company"] for r in rows] == ["Broken", "Quiet", "New"]
    assert rows[1]["status"] == "0 postings for 6 runs in a row"


def test_digest_has_company_health_sheet(tmp_path):
    out = digest.build_digest_workbook([], tmp_path / "d.xlsx", datetime.date(2026, 12, 9),
                                       company_health=[{"company": "Quiet", "status": "0 postings for 6 runs in a row",
                                                        "zero_runs": 6, "failed_runs": 0, "last_ok": "never",
                                                        "last_error": ""}])
    wb = openpyxl.load_workbook(out)
    assert wb.sheetnames == ["Daily digest", "Company health"]
    assert list(wb["Company health"].iter_rows(min_row=2, values_only=True))[0][:3] == \
        ("Quiet", "0 postings for 6 runs in a row", 6)


def test_end_of_day_digest_caption_mentions_silent_companies(env):
    feed, sent, run = env
    MAIN.HEALTH_FILE.parent.mkdir(parents=True, exist_ok=True)
    MAIN.HEALTH_FILE.write_text(json.dumps({"Acme": {"consecutive_zero": 9, "last_ok": None}}), "utf-8")
    feed["fail"] = False
    feed["jobs"] = []
    feed["eod"] = True
    run()
    assert any("found no jobs or failed" in c for c in feed.get("excel_attempts", []))


# ---- live postings fixture (fetched 2026-12-09 with the line-break-keeping readers) ----------

def test_live_fixture_decisions(matcher):
    rows = json.loads((ROOT / "tests" / "fixtures" / "live_postings_2026-12_linebreaks.json").read_text("utf-8"))
    out = {}
    for r in rows:
        j = Job(company=r["company"], title=r["title"], url=r["url"], description=r["desc"],
                location=r.get("location", "India"))
        out[(r["company"], r["title"])] = matcher.evaluate(j)
    assert out[("Schneider Electric", "Security Domain Leader GSC International")]   # kept, tagged (owner 2026-12-10)
    assert not out[("Alstom", "Security Validation (Audit & Pentest) Specialist")]
    assert not any(v for (c, t), v in out.items() if c == "AMD" and "Verification" in t)
    assert out[("AMD", "Security Engineer, Product Security")]
    assert out[("TE Connectivity", "SR INFORMATION SECURITY ANALYST")]


def test_short_posting_with_senior_title_is_kept_after_page_check(matcher, monkeypatch):
    # Owner rule (2026-12-10): main._with_details used to drop a senior title whose job page
    # still gave no years. Now it is kept and tagged.
    monkeypatch.setattr(MAIN.enrich, "add_detail", lambda j: False)   # page adds nothing
    j = job("Senior Security Analyst", desc="Short summary.")
    assert matcher.evaluate(j) and MAIN.needs_detail(j)
    kept = MAIN._with_details([j], matcher)
    assert kept == [j] and j.experience_note == "unspecified (senior-sounding title — verify)"
