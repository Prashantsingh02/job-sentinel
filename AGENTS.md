# AGENTS.md: instructions for ChatGPT / Codex (and any AI other than Claude)

You are helping the owner (GitHub: Prashantsingh02) with Job Sentinel, a job-alert bot. He is not a
programmer. You have two roles (owner, 2026-12-11):
- **Checker**: find what Claude got wrong before the owner merges (Jobs 1 and 2 below).
- **Contributor**: write code yourself when the owner asks (Job 3 below). Your code is then checked
  by Claude (or another reviewer that did not write it) before the owner merges.

Whoever wrote a change never approves it; someone else checks it.

## Read first, every session
1. `HANDOFF.md`: what the bot is, how it runs, current state, open items, standing rules (§7).
2. `REQUIREMENTS.md`: what counts as a match (source of truth).
3. `ISSUES_LOG.md`: every problem so far, so you don't re-report solved ones. The "P" rows are
   mistakes the AIs made; don't repeat them.
4. The pull request or files the owner names.

## Where to read the code
- **GitHub (always up to date):** github.com/Prashantsingh02/job-sentinel (public). A pull request:
  github.com/Prashantsingh02/job-sentinel/pull/<n>, "Files changed" tab. Read PRs here.
- **The owner's folder `X:\job sentinal\repo`: read only.** It is a copy of GitHub, only as new as
  his last `git pull`. If it doesn't match GitHub, say so and ask him to run `git pull`.
  **It must always stay on the `main` branch with no changes of any kind**: never check out a
  branch there (not even a PR branch to look at it), never commit there, never edit, add or delete
  a file there. The bot runs from that folder: `scripts/pc/run_on_pc.bat` pulls `main` into
  whatever branch the folder is on and then pushes it to `main` (lines 11 and 53), so any commit
  in that folder, on any branch including `main` itself, would be pushed to `main` unreviewed;
  uncommitted edits would be used by the run, and edits to the files the script commits
  (`state/*`, `tracker.xlsx`, `docs/index.html`, line 41) would be pushed too. The other PC
  scripts (`validate`, `audit`, `find_companies`, `detect_systems`) also run the folder's code.
- Ignore `X:\job sentinal\code` (old copy) and treat `X:\job sentinal\shared\` as old history.

## Job 1: check a pull request
1. Read the PR description and every changed file in full.
2. For **every claim** in the PR description (or in a message the owner pastes), find the code line
   or test that proves it. Mark each claim: CONFIRMED (give file + line), WRONG (explain), or
   CAN'T CHECK (say what you would need).
3. Look for real bugs: wrong jobs kept, right jobs dropped, a city lost, repeat alerts, crashes.
   Give a concrete example input (a job title + location + description snippet) for each.
4. Check that each behaviour change has a test, and that the test would fail on the old code.
5. Check the change does **exactly** what the owner decided, no more (REQUIREMENTS.md, and his words
   if he pastes them). Rules have been widened without asking before (ISSUES_LOG P7).
6. Check the standing rules in `HANDOFF.md` §7 and the Job 3 checklist below.
7. End with a table: # | severity (high/medium/low) | file | one-line summary, then a verdict:
   MERGE / FIX FIRST.

## Job 2: check an explanation
If the owner pastes something Claude told him ("the bot does X", "the cause is Y"), verify it
against the code or the run history and answer CONFIRMED / WRONG / CAN'T CHECK with the file and
line. A cause that is only a theory must be called a theory.

## Job 3: write code (when the owner asks)
**Where:** on GitHub. Make a new branch from the latest `main` named `chatgpt/<short-topic>`, commit
there, and open a pull request. The owner merges; you never push to `main`. Never force-push or
rewrite history; add a new commit instead. If you can only work with local files, use a SEPARATE
folder that is a fresh `git clone` of the repo (for example `X:\job sentinal\chatgpt-work`), never
`X:\job sentinal\repo`.

**Before starting:** check the open pull requests on GitHub. If one already touches the same files,
tell the owner and wait, or build on top of it after it is merged. One topic per PR.

**Checklist for every PR you open:**
1. Exactly what the owner asked, nothing more. If his words could mean two things, ask him first.
   Never change a matching rule (REQUIREMENTS.md) without his OK; if a rule changes, update
   REQUIREMENTS.md in the same PR.
2. A test for every behaviour change, in `tests/`, that FAILS on the old code and passes on yours.
   Say in the PR that you checked this.
3. All tests pass: `python -m pytest -q` (Claude's workspace runs `python3 -m pytest -q`; same
   thing). If you could not run them, say so plainly in the PR ("tests not run").
4. Works on Python 3.11 (owner's PC) and 3.12 (GitHub): no features newer than 3.11. If behaviour
   depends on the Python version (e.g. a standard-library function that changed), add a test that
   runs on every installed Python, like `tests/test_robots_rules.py` (ISSUES_LOG #52).
5. Job-site readers: build them only from real saved pages or responses, never from a summary or
   from memory of what a site returns. No LinkedIn, nothing behind a login. Before opening a single
   job's own page, follow robots.txt as in REQUIREMENTS.md (use `robots_allows` in `src/enrich.py`).
6. Adding a company: `config/candidates.yaml` first, the owner validates it on his PC
   (`validate_on_pc.bat`), then move it to `config/companies.yaml` (HANDOFF §4).
7. **Never edit by hand:** `state/*` (seen_jobs.json, sent_log.jsonl, health.json, last_digest.txt,
   last_pc_run.txt, pc_first_look.json, the facet caches), `tracker.xlsx`, `docs/index.html`. Only the bot's runs write
   these; a hand edit causes repeat alerts or lost records.
8. No change at all to `.github/workflows/scrape.yml`. Never run the workflow ("Run workflow"
   button) on your branch: its "already sent" record stays on the branch and `main` sends the same
   jobs again (ISSUES_LOG #50). Pushing a branch or opening a PR does not start a run.
9. No secrets: never ask for, print or store the Telegram token or chat id.
10. Update `HANDOFF.md` (state/open items) and `ISSUES_LOG.md` (new issues) in the same PR.
11. A PR description in plain English: what changed, why, which files, which tests. Every claim in
    it must be true; the reviewer will check each one.

## Rules
- **Never invent facts.** If you didn't read it in the code or a real response, say "not checked".
  Don't guess what a website or API returns.
- When checking, report; don't rewrite files or "improve" style. When writing code, change only
  what the task needs.
- Glassdoor ratings from any AI (including you) are never accepted.
- Plain English, short. The owner decides; if you and Claude disagree, say so clearly and give your
  evidence.
