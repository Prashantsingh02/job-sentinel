"""Turn a clone of Prashantsingh02/job-sentinel into a clean copy for a NEW owner.

Run it ONCE, inside the freshly cloned folder, BEFORE pushing to the new owner's GitHub:
    python scripts\\start_fresh_copy.py --profile software_development
Standard library only (works before the Python packages are installed).

What it does
1. Sets `active_profile:` in config/settings.yaml (which job family the bot looks for).
2. Deletes the previous owner's bot memory so the new owner starts clean:
   state/seen_jobs.json, state/sent_log.jsonl, state/health.json, state/last_digest.txt,
   tracker.xlsx, docs/index.html. (The bot creates them again on its first run.)
   KEEPS state/workday_facets.json and state/oracle_facets.json: which "India" filter each
   company's job site uses. They don't depend on the job family and save time on the first run.
3. Writes state/last_pc_run.txt so the FIRST PC run looks back --lookback-days days (max 14)
   instead of only 1 day.
4. Replaces AGENTS.md, CLAUDE.md, REQUIREMENTS.md with versions for the new owner and puts a note
   at the top of README.md, HANDOFF.md and ISSUES_LOG.md (they describe the original bot).
It does NOT touch git: the setup guide gives the git commands.
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MARKER = "<!-- fresh-copy -->"
OWNER_STATE = ["state/seen_jobs.json", "state/sent_log.jsonl", "state/health.json",
               "state/last_digest.txt", "tracker.xlsx", "docs/index.html"]
ORIGINAL = "github.com/Prashantsingh02/job-sentinel"

BANNER = (f"{MARKER}\n> **This is a copy.** It was made on {{date}} from {ORIGINAL} (a cybersecurity job bot) and "
          "set up for **{label}** jobs. This file describes the ORIGINAL bot: its technical parts (how the code, "
          "readers, runs and state work) still apply; its owner-specific parts (Prashant's decisions, his X:\\ "
          "folders, his run history, cybersecurity keywords) do not. The rules for this copy are in "
          "`REQUIREMENTS.md`; instructions for AIs in `AGENTS.md`.\n\n")

AGENTS = f"""{MARKER}
# AGENTS.md: instructions for ChatGPT / Codex / Claude (this copy)

This repo is a personal copy of Job Sentinel (original: {ORIGINAL}), set up on {{date}} for the
owner of THIS GitHub account to find **{{label}}** jobs. The owner is a fresher and may not be a
programmer: explain in plain English, give exact commands and click steps, and ask before assuming.

## Read first
1. `NEW_OWNER_SETUP.md` (how this copy was set up), and `REQUIREMENTS.md` (what counts as a match).
2. `config/settings.yaml`, profile `{{profile}}` (keywords, exclusions, search words, max years).
3. `HANDOFF.md` and `ISSUES_LOG.md` describe the ORIGINAL cybersecurity bot: the technical facts apply here,
   the owner-specific ones do not.

## Rules
- **Never invent facts.** Before saying how the bot behaves, read the code. If you didn't read it, say "not checked".
  Never invent a company's job-board address: every new company is tested with the validate tool first.
- **Never ask for, print, store or commit the Telegram bot token or chat id.** They live only in GitHub
  Secrets and in the owner's private `job-sentinel-secrets.txt` file outside the repo folder.
- No LinkedIn, nothing behind a login. Respect robots.txt as the code already does.
- Never edit `state/*`, `tracker.xlsx` or `docs/index.html` by hand: only the bot's runs write them.
- Any code change: run `python -m pytest -q` (all tests must pass) and add a test for the change.
- The tests check the original cybersecurity rules on purpose (they pass in every copy); the
  `{{profile}}` rules are tested in `tests/test_search_profile.py`.
"""

CLAUDE = f"""{MARKER}
# CLAUDE.md

Read `AGENTS.md` first: the same instructions apply to Claude in this copy.
"""

REQUIREMENTS = f"""{MARKER}
# Requirements: what counts as a match (this copy)

Profile: `{{profile}}` in `config/settings.yaml` (active since {{date}}). If the code and this file
disagree, this file is what the owner wants and the code is a bug.

| Rule | Value | Where |
|---|---|---|
| Job family | {{label}}: every software role EXCEPT front-end only: backend / SDE, full-stack, DevOps / SRE / cloud, mobile (Android, iOS, Flutter, React Native), QA / SDET / testers / test automation, data engineering, machine learning / AI engineering (incl. NLP / LLM / computer vision / deep learning ENGINEER titles). NOT included (owner can add): Data Scientist, Applied Scientist, "Systems Engineer", "Graduate Engineer Trainee", "Associate Consultant", plain "Engineer II" | `keywords` |
| Keyword | Must be in the job TITLE (e.g. "Software Engineer", "Backend Developer", "SDET", "Test Engineer", "Test Analyst", "Data Engineer", "NLP Engineer"). Words in the description never count | `keywords`, `title_only: true`; `src/matcher.py` `Matcher.evaluate` |
| Front-end | Rejected: titles with front-end, UI, UX, React (not React Native), Angular, Vue, Next.js, web design, UNLESS the title also says full-stack, backend, Node, Java, Python, Golang (not just "Go"), .NET, PHP, Django, Spring, DevOps, mobile, Android or iOS. "UI Automation" / "UI Test" titles are QA, not front-end | `extra_exclude_title_patterns` |
| Experience | Jobs asking MORE than **2 years** are dropped. No experience stated = kept, tagged "unspecified" | `max_experience_years` |
| Seniority | Rejected: VP, Director, Executive, Head of, Chief, Principal, Distinguished, Fellow, Manager, Tech Lead. "Senior", "Staff", "Lead" are kept but tagged "senior-sounding title - verify" | `DEFAULT_EXCLUDE_TITLE_PATTERNS`, `src/matcher.py` |
| Other rejects | Sales, business development, solutions (pre-sales) engineer, technical support, "business/content/curriculum/... developer", software asset / licensing / procurement | same |
| Location | India (any city, onsite / hybrid / remote) or remote open to India / APAC / worldwide. US-only or other-region-only remote is rejected | `location_ok`, `src/matcher.py` |
| Ranking | Remote first, then region-unclear remote, hybrid, onsite | `Matcher.evaluate` |
| Companies | The list in `config/companies.yaml` (inherited from the original bot; many are security companies that also hire software engineers). Zscaler and Accenture are switched off there (`enabled: false`) by the original owner: change to `enabled: true` if wanted | `config/companies.yaml` |
| Freshness | Jobs with a known posting date older than 14 days are not sent | `FRESH_DAYS`, `src/main.py` |
"""


def label_of(settings_text: str, profile: str) -> str:
    """Read `label:` inside the profile's `search:` block without a YAML library."""
    m = re.search(rf"^  {re.escape(profile)}:\s*$(.*?)(?=^  \S|^\S|\Z)", settings_text, re.M | re.S)
    if not m:
        return ""
    lab = re.search(r"^\s+label:\s*(.+?)\s*$", m.group(1), re.M)
    return lab.group(1).strip().strip("'\"") if lab else profile.replace("_", " ")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--profile", required=True, help="profile name in config/settings.yaml, e.g. software_development")
    ap.add_argument("--lookback-days", type=int, default=14, help="how far back the FIRST PC run looks (1-14, default 14)")
    ap.add_argument("--force", action="store_true",
                    help="run again even if already prepared: DELETES this copy's own bot memory too")
    a = ap.parse_args(argv)

    settings = ROOT / "config" / "settings.yaml"
    if not settings.exists():
        print("ERROR: run this inside the job-sentinel folder (config/settings.yaml not found).")
        return 1
    text = settings.read_text("utf-8")
    label = label_of(text, a.profile)
    if not label:
        print(f"ERROR: profile '{a.profile}' not found in config/settings.yaml.")
        return 1
    agents = ROOT / "AGENTS.md"
    if agents.exists() and MARKER in agents.read_text("utf-8") and not a.force:
        print("This copy was already prepared (AGENTS.md has the fresh-copy note). Nothing changed.")
        print("(--force redoes it and DELETES this copy's own memory: jobs already sent would be sent again.)")
        return 0
    if not 1 <= a.lookback_days <= 14:
        print("ERROR: --lookback-days must be between 1 and 14.")
        return 1

    today = datetime.now(timezone.utc).date().isoformat()
    fill = {"date": today, "label": label, "profile": a.profile}

    # 1. active profile
    new_text, n = re.subn(r"^active_profile:\s*\S+", f"active_profile: {a.profile}", text, count=1, flags=re.M)
    if n != 1:
        print("ERROR: no 'active_profile:' line found in config/settings.yaml.")
        return 1
    settings.write_text(new_text, "utf-8")
    print(f"[1/4] config/settings.yaml: active_profile = {a.profile} ({label})")

    # 2. previous owner's memory
    for rel in OWNER_STATE:
        p = ROOT / rel
        if p.exists():
            p.unlink()
            print(f"[2/4] deleted {rel}")
    print("[2/4] kept state/workday_facets.json and state/oracle_facets.json (company India filters)")

    # 3. first PC run window: pc_cutoff() = the day before the mark, never more than 14 days back
    mark = datetime.now(timezone.utc) - timedelta(days=a.lookback_days - 1)
    (ROOT / "state").mkdir(exist_ok=True)
    (ROOT / "state" / "last_pc_run.txt").write_text(mark.isoformat(timespec="seconds") + "\n", "utf-8")
    print(f"[3/4] first PC run will look back {a.lookback_days} day(s)")

    # 4. documents for the new owner
    (ROOT / "AGENTS.md").write_text(AGENTS.format(**fill), "utf-8")
    (ROOT / "CLAUDE.md").write_text(CLAUDE, "utf-8")
    if a.profile == "software_development":          # the rules text below describes this profile only
        req = REQUIREMENTS.format(**fill)
    else:
        req = (f"{MARKER}\n# Requirements (this copy)\n\nThe matching rules are profile `{a.profile}` in "
               "`config/settings.yaml` (keywords, max_experience_years, exclusions, search words). "
               "Location rules: `location_ok` in `src/matcher.py`. Write the owner's decisions here.\n")
    (ROOT / "REQUIREMENTS.md").write_text(req, "utf-8")
    for name in ("README.md", "HANDOFF.md", "ISSUES_LOG.md"):
        p = ROOT / name
        if p.exists():
            body = p.read_text("utf-8")
            if MARKER not in body:
                p.write_text(BANNER.format(**fill) + body, "utf-8")
    print("[4/4] wrote AGENTS.md, CLAUDE.md, REQUIREMENTS.md; added a 'this is a copy' note to README.md, HANDOFF.md, ISSUES_LOG.md")
    print("\nDone. Next: follow the setup guide (create your GitHub repo and push this folder to it).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
