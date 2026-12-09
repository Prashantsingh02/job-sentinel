# Job Sentinel

A free job-alert bot. It reads the job sites of ~200 chosen companies, keeps cybersecurity roles
that need **0-3 years** and are **in India or remote open to India**, and sends each new job once
to **Telegram** (plus an Excel file per run and a daily digest). No LinkedIn, no logins, no paid
services.

**New here (human or AI)? Read [`HANDOFF.md`](HANDOFF.md) first.** It has the current state, how
everything runs, open items and the rules.

| Document | What it is |
|---|---|
| [`HANDOFF.md`](HANDOFF.md) | Full current state, how it runs, open items, standing rules |
| [`REQUIREMENTS.md`](REQUIREMENTS.md) | Exactly which jobs count as a match (source of truth) |
| [`ISSUES_LOG.md`](ISSUES_LOG.md) | Every problem found so far: cause, fix, PR |
| [`AGENTS.md`](AGENTS.md) | Instructions for ChatGPT / other AIs (independent checker) |
| [`CLAUDE.md`](CLAUDE.md) | Instructions for Claude |
| [`scripts/pc/README.md`](scripts/pc/README.md) | Running the PC part (Workday and sites that block GitHub) |

## How it works

```
config/companies.yaml (206 enabled companies)
   |-- 120 read by GitHub Actions (schedule: 10:16 / 14:16 / 18:16 / 22:16 IST)
   |-- 86 read from the owner's PC (Workday blocks GitHub): scripts/pc/run_on_pc.bat
        |
        v
readers per job system (src/adapters/): Workday, Greenhouse, Lever, Ashby, SmartRecruiters,
Oracle Recruiting Cloud, Eightfold, SuccessFactors, Jibe/iCIMS, Avature, careers-site sitemaps,
Amazon, Google, Apple
        |
        v
matcher (src/matcher.py): security keywords in the title (or specific ones in the description)
-> reject senior / sales titles and Zscaler -> India or remote-open-to-India -> <= 3 years
        |
        v
seen-jobs memory (state/seen_jobs.json, 180 days) -> only NEW jobs
        |
        v
Telegram message per job + Excel of the run; daily digest Excel at the first run after 22:00 IST;
health warning for companies that keep failing
```

- One broken company never stops a run; it shows up in the health warning instead.
- A job is remembered only after Telegram (or email) accepted it, so an outage means a retry, not a
  lost job. Job identity = company + the job system's own job id (titles can change without a repeat).
- Retries with backoff on rate limits; Workday requests are paced per site.
- At most 60 jobs per run; the rest go in the next run.

**Note:** as of 2026-12-10 the GitHub schedule has never started on its own (manual runs work).
See `HANDOFF.md` §3.

## Running it

GitHub: repo -> **Actions -> Job Sentinel -> Run workflow** (switches: `seed`, `validate`,
`workday_diagnose`). Secrets: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` (optional `SMTP_*` for email).

PC (Windows Command Prompt):
```
cd /d "X:\job sentinal\repo"
git pull
"X:\job sentinal\repo\scripts\pc\run_on_pc.bat"
```

Locally: `pip install -r requirements.txt`, then `python -m src.main --dry-run` (prints matches,
sends nothing) and `python -m pytest -q`.

## Adding a company
1. Add it to `config/candidates.yaml` (name, `ats`, `slug` and the reader's address fields; see
   existing entries in `config/companies.yaml` for each system).
2. Test it: `validate_on_pc.bat` on the PC, or the `validate` switch on GitHub.
3. If it passes with sample titles that clearly belong to that company, move it to
   `config/companies.yaml`.

## Excel files
- `tracker.xlsx` (in the repo): archive of every job sent. The bot is the only writer; don't edit
  and push it (Excel files can't be merged). It has an "Applied?" Yes/No column for a downloaded copy.
- Per-run Excel and the daily digest arrive in Telegram.

## Etiquette
Reads the same public job feeds each company's own careers page uses, at low volume. No LinkedIn,
nothing behind a login, robots.txt respected (Goldman Sachs is skipped for that reason).
