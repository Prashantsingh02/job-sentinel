"""Search words and title pre-filters come from the active settings profile (2026-12-17).

Two promises are tested here:
1. The owner's `cybersecurity` profile (no `search:` section) makes every reader search for exactly
   the same words as before this change.
2. The `software_development` profile (a friend's copy) makes the readers search for its words, and
   the matcher keeps software roles but drops front-end-only roles.
"""
from urllib.parse import parse_qs, unquote, urlparse

import pytest

from src import main, search_profile
from src.adapters import (amazon, avature, bigtech, eightfold, jibe, microsoft, oracle, successfactors,
                          workday as W)
from src.http_client import HttpError
from src.matcher import DEFAULT_EXCLUDE_TITLE_PATTERNS, Matcher
from src.models import Company, Job

SOFT = ["software", "developer", "devops", "SDET", "data engineer", "machine learning"]


def _requested_terms(monkeypatch):
    """Run every searching reader against fake sites; return {reader: [words it searched for]}."""
    got: dict[str, list[str]] = {}

    def rec(name, term):
        lst = got.setdefault(name, [])
        if term not in lst:
            lst.append(term)

    # Workday (with and without the board's India filter)
    def wd_call(fn, url, body):
        rec("workday-india" if body.get("appliedFacets") else "workday-world", body["searchText"])
        return {"total": 0, "jobPostings": []}
    monkeypatch.setattr(W, "_wd_call", wd_call)
    wdc = Company(name="X", ats="workday", slug="x", workday_host="x.wd1.myworkdayjobs.com", workday_path="E")
    monkeypatch.setattr(W, "_india_filter", lambda c, u, t: {"param": "locations", "ids": ["1"]})
    list(W.fetch(wdc))
    monkeypatch.setattr(W, "_india_filter", lambda c, u, t: None)
    list(W.fetch(wdc))

    # Oracle (India id known / unknown)
    monkeypatch.setattr(oracle, "_base", lambda c: ("h", "s"))

    def or_json(url, **k):
        import re as _re
        m = _re.search(r'keyword="([^"]*)"', url) or _re.search(r"keyword=([^,&]*)", url)
        rec("oracle-" + ("india" if "locationId=1" in url or "locationId%3D1" in url else "world"),
            unquote(m.group(1) if m else "?").strip('"'))
        return {"items": [{"requisitionList": [], "TotalJobsCount": 0}]}
    monkeypatch.setattr(oracle, "get_json", or_json)
    for loc in ("1", None):
        monkeypatch.setattr(oracle, "_india_id", lambda c, b, s, loc=loc: loc)
        try:
            list(oracle.fetch(Company(name="O", ats="oracle", slug="o")))
        except HttpError:
            pass

    # Eightfold
    monkeypatch.setattr(eightfold, "_get", lambda c, url: (rec("eightfold", parse_qs(urlparse(url).query)["query"][0]), {})[1])
    try:
        list(eightfold.fetch(Company(name="E", ats="eightfold", slug="e", eightfold_host="h", eightfold_domain="d")))
    except HttpError:
        pass

    # Jibe
    monkeypatch.setattr(jibe, "get_json", lambda url, **k: (rec("jibe", parse_qs(urlparse(url).query)["keywords"][0]), {"jobs": []})[1])
    list(jibe.fetch(Company(name="J", ats="jibe", slug="j", jibe_host="h")))

    # SuccessFactors RSS feed mode
    monkeypatch.setattr(successfactors, "get_text", lambda url, **k: (rec("successfactors", parse_qs(urlparse(url).query)["keywords"][0]), "<rss></rss>")[1])
    list(successfactors.fetch(Company(name="S", ats="successfactors", slug="s", sf_url="https://h", sf_feed_locale="en_US")))

    # Avature ("<term> India" first)
    monkeypatch.setattr(avature, "get_text", lambda url, **k: (rec("avature", parse_qs(urlparse(url).query)["search"][0].removesuffix(" India")), "")[1])
    with pytest.raises(HttpError):            # nothing readable at all is reported, after every word was tried
        list(avature.fetch(Company(name="A", ats="avature", slug="a", avature_url="https://h/SearchJobs/")))

    # Google: an empty first page is reported as an error, so only the first word is seen
    monkeypatch.setattr(bigtech, "get_text", lambda url, **k: (rec("google", parse_qs(urlparse(url).query)["q"][0]), "")[1])
    with pytest.raises(HttpError):
        list(bigtech.fetch_google(Company(name="G", ats="google", slug="g")))

    # Amazon / Microsoft
    monkeypatch.setattr(amazon, "get_json", lambda url, params=None, **k: (rec("amazon", (params["base_query"], params.get("country", ""))), {})[1])
    list(amazon.fetch(Company(name="Amazon", ats="amazon", slug="amazon")))
    monkeypatch.setattr(microsoft, "get_json", lambda url, params=None, **k: (rec("microsoft", (params["q"], params.get("lc", ""))), {})[1])
    list(microsoft.fetch(Company(name="Microsoft", ats="microsoft", slug="microsoft")))
    return got


BUILTIN = {
    "workday-india": W.INDIA_SEARCH_TERMS,
    "workday-world": W.SEARCH_TERMS,
    "oracle-india": oracle.INDIA_TERMS,
    "oracle-world": oracle.WORLD_TERMS,
    "eightfold": eightfold.TERMS,
    "jibe": jibe.TERMS,
    "successfactors": successfactors.TERMS,
    "avature": avature.TERMS,
    "google": bigtech.TERMS[:1],
    "amazon": [(q["base_query"], q["country"]) for q in amazon.QUERIES],
    "microsoft": [(q["q"], q.get("lc", "")) for q in microsoft.QUERIES],
}


def test_cybersecurity_profile_searches_exactly_the_builtin_words(monkeypatch):
    main.load_settings("cybersecurity")
    assert not search_profile.is_custom()
    assert search_profile.label() == "cybersecurity"
    assert _requested_terms(monkeypatch) == BUILTIN
    # The pre-filters are the readers' own
    assert search_profile.title_prefilter(W._PLAUSIBLE) is W._PLAUSIBLE
    assert [p.pattern for p in search_profile.title_excludes(W._EXCLUDED_TITLE)] == DEFAULT_EXCLUDE_TITLE_PATTERNS


def test_unconfigured_scripts_read_the_active_profile_from_settings(monkeypatch):
    # validate / audit never call configure(): they read the active profile in config/settings.yaml
    import yaml
    raw = yaml.safe_load(search_profile.SETTINGS.read_text("utf-8"))
    prof = raw["profiles"][raw["active_profile"]]
    monkeypatch.setattr(search_profile, "_state", None)
    assert search_profile.is_custom() == bool((prof.get("search") or {}).get("terms"))
    assert search_profile.label() == ((prof.get("search") or {}).get("label") or "cybersecurity")


def test_cybersecurity_match_config_unchanged():
    cfg, cap = main.load_settings("cybersecurity")
    assert cfg.exclude_title_patterns == DEFAULT_EXCLUDE_TITLE_PATTERNS
    assert cfg.exclude_companies == ["Zscaler"] and cfg.max_experience_years == 3 and cap == 60


def test_software_profile_searches_its_words(monkeypatch):
    main.load_settings("software_development")
    assert search_profile.is_custom() and search_profile.label() == "software development"
    got = _requested_terms(monkeypatch)
    for name in ("workday-india", "oracle-india", "eightfold", "jibe", "successfactors", "avature"):
        assert got[name] == SOFT, name
    assert got["workday-world"] == got["oracle-world"] == ["software", "developer"]
    assert got["google"] == ["software"]
    assert got["amazon"] == [(t, "IND") for t in SOFT] + [("software engineer virtual", "")]
    assert got["microsoft"] == [(t, "India") for t in SOFT] + [("software engineer", "")]


def test_software_profile_settings():
    cfg, _ = main.load_settings("software_development")
    assert cfg.max_experience_years == 2
    assert cfg.exclude_companies == []
    assert cfg.exclude_title_patterns[:len(DEFAULT_EXCLUDE_TITLE_PATTERNS)] == DEFAULT_EXCLUDE_TITLE_PATTERNS
    assert len(cfg.exclude_title_patterns) == len(DEFAULT_EXCLUDE_TITLE_PATTERNS) + 3
    # Workday / sitemap pre-check uses the same exclusions (a front-end title is not opened)
    assert W.worth_detail_fetch("Frontend Developer", "Pune, India") is False
    assert W.worth_detail_fetch("Backend Developer", "Pune, India") is True
    assert W.worth_detail_fetch("Security Analyst", "Pune, India") is False   # not a software title
    # title-only profile: a page is opened only if the title has a keyword (fewer Workday requests)
    assert W.worth_detail_fetch("Mechanical Engineer", "Pune, India") is False
    assert W.worth_detail_fetch("Graduate Engineer Trainee", "Pune, India") is False
    assert W.worth_detail_fetch("Data Engineer", "Pune, India") is True


KEEP = [
    "Software Engineer", "Associate Software Engineer", "Software Development Engineer I", "SDE 1",
    "SDE-I (Backend)", "Graduate Software Engineer", "Software Engineer Intern", "Backend Developer",
    "Back-End Engineer", "Java Developer", "Python Developer", "Golang Engineer", ".NET Developer",
    "C++ Developer", "Full Stack Developer (React, Node)", "Full-Stack Engineer - React", "Fullstack Developer",
    "Software Engineer - Frontend & Backend", "DevOps Engineer", "Site Reliability Engineer", "SRE",
    "Cloud Engineer", "Platform Engineer", "Android Developer", "iOS Engineer", "React Native Developer",
    "Flutter Developer", "Mobile Engineer", "QA Automation Engineer", "SDET", "Software Development Engineer in Test",
    "Data Engineer", "Big Data Engineer", "Machine Learning Engineer", "ML Engineer", "AI Engineer",
    "Member of Technical Staff", "Salesforce Developer", "Web Developer", "JavaScript Developer",
    "Test Engineer", "Manual Tester", "UI Automation Engineer", "UI Test Automation Engineer",
    "NLP Engineer", "LLM Engineer", "Computer Vision Engineer", "Deep Learning Engineer", "Test Analyst",
    "Frontend Engineer (Node.js)",
]
DROP = [
    "Frontend Developer", "Front-End Engineer", "Front End Developer", "Senior Frontend Engineer",
    "UI Developer", "UI/UX Developer", "UI Engineer", "React Developer", "ReactJS Developer",
    "React.js Engineer", "Angular Developer", "Vue.js Developer", "Next.js Developer",
    "Software Engineer, Frontend", "Software Engineer - UI", "Web Designer & Developer",
    "Business Developer", "Content Developer", "Software Asset Analyst", "Software Licensing Specialist",
    "Engineering Manager", "Tech Lead - Backend", "Sales Engineer", "Solutions Engineer",
    "Director of Engineering", "Mechanical Engineer", "Accountant", "Security Analyst",
    "Senior UI Developer (Automation tools)", "LLM Trainer - Hindi", "NLP Linguist",
]


def _job(title, desc="0-2 years of experience required.", loc="Bengaluru, India"):
    return Job(company="Acme", title=title, url="u", location=loc, description=desc)


@pytest.fixture
def soft_matcher():
    cfg, _ = main.load_settings("software_development")
    return Matcher(cfg)


@pytest.mark.parametrize("title", KEEP)
def test_software_titles_kept(soft_matcher, title):
    assert soft_matcher.evaluate(_job(title)) is True, title


@pytest.mark.parametrize("title", DROP)
def test_non_software_or_frontend_titles_dropped(soft_matcher, title):
    assert soft_matcher.evaluate(_job(title)) is False, title


def test_software_experience_limit_is_2_years(soft_matcher):
    assert soft_matcher.evaluate(_job("Software Engineer", "Minimum 2 years of experience.")) is True
    assert soft_matcher.evaluate(_job("Software Engineer", "Minimum 3 years of experience.")) is False
    assert soft_matcher.evaluate(_job("Software Engineer", "Freshers welcome.")) is True   # unspecified = kept


def test_software_location_rules_same_as_owner(soft_matcher):
    assert soft_matcher.evaluate(_job("Software Engineer", loc="Remote - India")) is True
    assert soft_matcher.evaluate(_job("Software Engineer", loc="Austin, TX")) is False
    assert soft_matcher.evaluate(_job("Software Engineer", loc="Remote, US")) is False


def test_cybersecurity_matcher_does_not_take_software_jobs():
    cfg, _ = main.load_settings("cybersecurity")
    assert Matcher(cfg).evaluate(_job("Software Engineer")) is False
    assert Matcher(cfg).evaluate(_job("Security Analyst")) is True


def test_message_header_uses_profile_label(monkeypatch):
    from src import notifier
    sent = []
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "t")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "1")
    monkeypatch.setattr(notifier, "_send_one", lambda token, chat, msg: sent.append(msg))
    monkeypatch.setattr(notifier.time, "sleep", lambda s: None)
    main.load_settings("software_development")
    notifier.send_telegram_indexed([_job("Software Engineer")])
    main.load_settings("cybersecurity")
    notifier.send_telegram_indexed([_job("Security Analyst")])
    assert "1 new software development role(s)" in sent[0]
    assert "1 new cybersecurity role(s)" in sent[1]


PY_QA_TEXT = ("You will write Python scripts and work with our QA team and Java services. "
              "0-2 years of experience required.")


@pytest.mark.parametrize("title", ["Security Analyst", "SOC Analyst L1", "Network Engineer",
                                   "Incident Response Analyst", "Firewall Administrator",
                                   "Network Support Technician", "Business Analyst"])
def test_software_profile_ignores_keywords_in_the_description(soft_matcher, title):
    # Independent review 2026-12-17: these were SENT because the text mentions Python / QA / Java
    assert soft_matcher.evaluate(_job(title, desc=PY_QA_TEXT)) is False


def test_cybersecurity_still_matches_keywords_in_the_description():
    cfg, _ = main.load_settings("cybersecurity")
    assert cfg.title_only is False
    j = _job("Platform Engineer", desc="Run our UVM (unified vulnerability management) rollout. 1-3 years.")
    assert Matcher(cfg).evaluate(j) is True


def test_empty_exclusion_list_is_respected():
    search_profile.configure(None, [])
    assert search_profile.title_excludes(W._EXCLUDED_TITLE) == []


def test_lazy_settings_path_keeps_an_empty_exclusion_list(tmp_path, monkeypatch):
    f = tmp_path / "settings.yaml"
    f.write_text("active_profile: p\nprofiles:\n  p:\n    keywords: [x]\n    exclude_title_patterns: []\n"
                 "    title_only: 'false'\n", "utf-8")
    monkeypatch.setattr(search_profile, "SETTINGS", f)
    monkeypatch.setattr(search_profile, "_state", None)
    assert search_profile.title_excludes(W._EXCLUDED_TITLE) == []
    assert search_profile.title_prefilter(W._PLAUSIBLE) is W._PLAUSIBLE     # 'false' text is not true
