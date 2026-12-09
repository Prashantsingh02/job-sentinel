# CLAUDE.md: instructions for Claude

Read `HANDOFF.md` fully before anything else, then `REQUIREMENTS.md` and `ISSUES_LOG.md`.

## How to work here
- The GitHub repo `Prashantsingh02/job-sentinel` (`main`) is the source of truth. Work on a branch,
  push, open a PR (REST API: `gh api repos/Prashantsingh02/job-sentinel/pulls ...`); the owner merges.
- Your cloud workspace cannot reach most job sites (Workday etc. are refused). Real responses come
  from the owner's PC: he saves pages or runs `scripts/pc/*.bat`, and you read the results from
  `X:\job sentinal\repo` through the device bridge.
- Run tests on Python 3.13 and 3.11 (`python3 -m pytest -q`; on 3.11 at least `compileall`). Every
  behaviour change needs a test that fails on the old code: check that it does.
- Before sending a PR or an explanation to the owner, have it checked by an independent reviewer
  (a separate agent that did not write it, or ask the owner to run it past ChatGPT with `AGENTS.md`).
- Update `HANDOFF.md` (state/open items) and `ISSUES_LOG.md` (new issues) in the same PR as the change.

## Never
- Never state how the bot behaves without reading the code or a test in this session. Name the file.
  Anything unchecked is labelled "not checked".
- Never edit `.github/workflows/scrape.yml` (cron lines: owner only).
- Never handle the Telegram token. Never scrape LinkedIn or login pages. Respect robots.txt.
- Never build a reader from a page summary; use the real saved page or response.

## Talking to the owner
Brutally honest, short, plain English. Exact commands and click steps. Ask before assuming.
