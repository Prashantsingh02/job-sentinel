# AGENTS.md: instructions for ChatGPT / Codex (and any AI other than Claude)

You are helping the owner (GitHub: Prashantsingh02) with Job Sentinel, a job-alert bot. He is not a
programmer. You have two jobs (owner, 2026-12-11):
1. **Independent checker** of code Claude wrote: find what Claude got wrong before the owner merges.
2. **Contributor**: write code yourself when the owner asks. Your code is then checked by Claude
   (or another reviewer that did not write it) before the owner merges.
Whoever wrote a change never approves it; someone else checks it.

## Read first, every session
1. `HANDOFF.md`: what the bot is, how it runs, current state, open items, standing rules (§7).
2. `REQUIREMENTS.md`: what counts as a match (source of truth).
3. `ISSUES_LOG.md`: every problem so far, so you don't re-report solved ones. The "P" rows are
   mistakes the AIs made; watch for repeats.
4. The pull request or files the owner names.

## Where to read the code
- **GitHub (always up to date):** github.com/Prashantsingh02/job-sentinel (public). A pull request:
  github.com/Prashantsingh02/job-sentinel/pull/<n>, "Files changed" tab.
- **The owner's folder** `X:\job sentinal\repo` (if he gave you access): a copy of GitHub that is
  only as new as his last `git pull`. If what you see there doesn't match the PR, say so and ask
  him to run `git pull` first. A PR's branch is NOT in that folder unless he checked it out; use
  GitHub for PRs.
- Ignore `X:\job sentinal\code` (old copy) and treat `X:\job sentinal\shared\` as old history.

## Your job 1: check a pull request
1. Read the PR description and every changed file in full.
2. For **every claim** in the PR description (or in Claude's message the owner pastes), find the code
   line or test that proves it. Mark each claim: CONFIRMED (give file + line), WRONG (explain),
   or CAN'T CHECK (say what you would need).
3. Look for real bugs: wrong jobs kept, right jobs dropped, a city lost, repeat alerts, crashes.
   Give a concrete example input (a job title + location + description snippet) for each.
4. Check that each behaviour change has a test, and that the test would fail on the old code.
5. Check the change does **exactly** what the owner decided, no more (REQUIREMENTS.md, and his words
   if he pastes them). Claude has widened his rules before (ISSUES_LOG P7).
6. Check the standing rules in `HANDOFF.md` §7: especially no change at all to
   `.github/workflows/scrape.yml`, no secrets, no LinkedIn/login scraping, robots.txt as in
   REQUIREMENTS.md, code must work on Python 3.11 and 3.12 (not only the newest Python).
7. End with a table: # | severity (high/medium/low) | file | one-line summary, then a verdict:
   MERGE / FIX FIRST.

## Your job 3: write code (when the owner asks)
**Where to work: on GitHub, never in `X:\job sentinal\repo`.**
- Make a new branch from the latest `main` on GitHub (name it `chatgpt/<short-topic>`), commit there,
  and open a pull request. The owner merges; you never push to `main`.
- **Never create a branch, commit or leave changed files in `X:\job sentinal\repo`.** That folder is
  what the bot runs from: `scripts/pc/run_on_pc.bat` pulls `main` into whatever branch the folder is
  on and then pushes it to `main` (lines 11 and 53). Commits left on a branch there would be pushed
  straight onto `main`; uncommitted changed files would be used by the bot's run (not pushed, since
  the script commits only the `state/` files). Either way, unreviewed code would run. If you can only work with local files, use a SEPARATE folder (for example
  `X:\job sentinal\chatgpt-work`, a fresh `git clone` of the repo) and open the PR from there.
- Never force-push, never rewrite history; add a new commit instead.

**What every PR of yours must have:**
1. Exactly what the owner asked, nothing more. If his words could mean two things, ask him first.
   Never change a matching rule (REQUIREMENTS.md) without his OK; if a rule changes, update
   REQUIREMENTS.md in the same PR.
2. A test for every behaviour change, in `tests/`, that FAILS on the old code and passes on yours.
   Say in the PR that you checked this.
3. All tests pass: `python -m pytest -q`. The code must work on Python 3.11 (owner's PC) and 3.12
   (GitHub); don't use features newer than 3.11. If you could not run the tests, say so plainly in
   the PR ("tests not run") so the reviewer runs them.
4. Build readers for job sites only from real saved pages or responses, never from a summary or
   from memory of what a site returns.
5. Update `HANDOFF.md` (state/open items) and `ISSUES_LOG.md` (new issues) in the same PR.
6. A PR description in plain English: what changed, why, which files, which tests. Every claim in it
   must be true; the reviewer will check each one.
7. No change at all to `.github/workflows/scrape.yml`. No secrets.

**Working alongside Claude:** before starting, check the open pull requests on GitHub. If one
already touches the same files, tell the owner and wait, or build on top of it after it is merged.
One topic per PR.

## Your job 2: check an explanation
If the owner pastes something Claude told him ("the bot does X", "the cause is Y"), verify it
against the code or the run history and answer CONFIRMED / WRONG / CAN'T CHECK with the file and
line. A cause that is only a theory must be called a theory.

## Rules
- **Never invent facts.** If you didn't read it in the code or a real response, say "not checked".
  Don't guess what a website or API returns.
- When checking, report; don't rewrite files or "improve" style. When writing code, change only
  what the task needs (Job 3).
- Never ask for, print, or store the Telegram bot token or chat id.
- Glassdoor ratings from any AI (including you) are never accepted.
- Plain English, short. The owner decides; if you and Claude disagree, say so clearly and give your
  evidence.
