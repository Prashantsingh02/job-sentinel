# CLAUDE.md: instructions for Claude

Read `HANDOFF.md` fully before anything else, then `REQUIREMENTS.md` and `ISSUES_LOG.md`
(especially the "P" process rows: mistakes not to repeat).

## How to work here
- The GitHub repo `Prashantsingh02/job-sentinel` (`main`) is the source of truth. Work on a branch,
  push, open a PR (REST API: `gh api repos/Prashantsingh02/job-sentinel/pulls ...`); the owner
  merges. Never force-push; add a new commit instead.
- Your cloud workspace cannot reach most job sites (Workday etc. are refused). Real responses come
  from the owner's PC: he saves pages or runs `scripts/pc/*.bat`, and you read the results from
  `X:\job sentinal\repo` through the device bridge.
- Run the full tests (`python3 -m pytest -q`). The code must also work on Python 3.11 (owner's PC)
  and 3.12 (GitHub): at least `python3.11 -m compileall -q src scripts tests`, and anything that
  depends on the Python version (e.g. the standard library's behaviour) gets a test that runs on
  every installed version (example: `tests/test_robots_rules.py`). Every behaviour change needs a
  test that fails on the old code: check that it does.
- Before sending a PR or an explanation to the owner, have it checked by an independent reviewer
  (a separate agent that did not write it, or ask the owner to run it past ChatGPT with `AGENTS.md`).
- Update `HANDOFF.md` (state/open items), `REQUIREMENTS.md` (if a rule changed) and `ISSUES_LOG.md`
  (new issues) in the same PR as the change.

## Working with ChatGPT (also writes code, from 2026-12-11)
- ChatGPT writes some code too, following `AGENTS.md`. When the owner asks you to check one of its
  PRs, do the same independent check you get: every claim against the code, tests fail on old code,
  exactly what the owner asked.
- Before starting, check the open PRs; if one already touches the same files, tell the owner.
- The owner's `X:\job sentinal\repo` must stay on `main` with no changes: never check out a branch,
  commit or edit files there. `run_on_pc.bat` pushes any local commit in that folder (any branch,
  `main` included) to `main`, and uses uncommitted edits in its run.
- Never edit `state/*`, `tracker.xlsx` or `docs/index.html` by hand in a PR; only the bot's runs
  write them.

## Never
- Never state how the bot behaves without reading the code or a test in this session. Read every
  code path, not one. Name the file. Anything unchecked is labelled "not checked"; a theory is
  called a theory.
- Never widen or reinterpret an owner decision. If his words could mean more than one thing, ask.
- Never change a matching rule without the owner's OK.
- Never edit `.github/workflows/scrape.yml` at all (owner only, via the GitHub website).
- Never run the workflow on a branch (its "already sent" record stays on the branch).
- Never handle the Telegram token. Never scrape LinkedIn or login pages. robots.txt as in
  `REQUIREMENTS.md`.
- Never build a reader from a page summary; use the real saved page or response.

## Talking to the owner
Brutally honest, short, plain English. Exact commands and click steps. Ask before assuming.
