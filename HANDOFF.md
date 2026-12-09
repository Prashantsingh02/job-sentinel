# Job Sentinel: handoff (read this first)

Last updated: 2026-12-10 00:40 IST, by Claude. Every statement below was checked against the code on
`main` at that time; file references are given so it can be re-checked. Where something is NOT
verified, it says so.

## 1. What it is

A job-alert bot. It reads the job sites of a fixed list of companies (`config/companies.yaml`),
keeps only cybersecurity jobs that fit the rules in `REQUIREMENTS.md` (0-3 years, India or remote
open to India), and sends each NEW job once to Telegram, with an Excel file of the run. No LinkedIn,
no logins, no paid services. The owner (GitHub: Prashantsingh02) is not a programmer and approves
every change by merging pull requests.

## 2. Where everything lives

| What | Where |
|---|---|
| Code + config + bot memory (source of truth) | GitHub `Prashantsingh02/job-sentinel`, branch `main` (PUBLIC repo) |
| Copy used by the PC runs | `X:\job sentinal\repo` on the owner's PC (a git clone; `git pull` updates it) |
| Old working copy | `X:\job sentinal\code`: may lag behind GitHub. Do not use it as the truth. |
| History (ledger, research, reviews, old plan) | `X:\job sentinal\shared\` and `X:\job sentinal\PLAN.md` (written 2026-12-08; partly out of date, this file supersedes it) |
| Telegram secrets for GitHub | GitHub repo Secrets `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` (optional SMTP_* for email) |
| Telegram secrets for the PC | `X:\job-sentinel-private\job-sentinel-secrets.txt`, outside the repo. NEVER paste the token into any AI chat or file. |
| Every issue found so far | `ISSUES_LOG.md` |
| Matching rules | `REQUIREMENTS.md` |

## 3. How it runs

There are two runners. Which one scans a company: `Company.where` in `src/models.py`:
`runner` field if set, otherwise Workday companies -> `pc`, everything else -> `github`.

On `main` (2026-12-10): **206 enabled companies, 120 on GitHub, 86 on the PC** (83 Workday + RTX,
Google, Apple, which have `runner: pc`). 10 more are in the file with `enabled: false`.

### GitHub runs (`.github/workflows/scrape.yml`)
- Schedule: cron `46 4/8/12/16 * * *` UTC = **10:16, 14:16, 18:16, 22:16 IST**. The comment above
  those lines still says ":17"; it is stale. **Only the owner edits the cron lines** (see §7).
- **Status: the schedule has never fired.** Manual runs ("Run workflow" button) work and send
  Telegram alerts. Likely cause: earlier cron edits were committed under an author with no GitHub
  account. The owner re-committed the cron himself (commit db2592d, 2026-12-09 22:01 IST). First real
  test: 10:16 IST on 2026-12-10. If no run appears in the Actions tab by ~10:45, write a GitHub
  Support ticket (draft one with the facts above).
- Manual switches: `seed` (remember everything, send nothing), `validate` (test
  `config/candidates.yaml` from GitHub), `workday_diagnose`.
- Freshness on GitHub: an unseen job whose posting date is known and older than 14 days
  (`FRESH_DAYS` in `src/main.py`) is remembered silently, not sent. Unknown dates are sent.

### PC runs (`scripts/pc/*.bat`, owner double-clicks)
- `run_on_pc.bat`: `git pull`, Python venv, `python -m src.main --where pc`, then commits the
  `state/` files and pushes, verifying GitHub really has the commit.
- **Time window** (`pc_cutoff` in `src/main.py`): postings dated on or after the day BEFORE the last
  PC run (`state/last_pc_run.txt`). First ever run: yesterday only. Never more than 14 days back.
  Workday postings older than that are skipped inside the reader (`POSTED_SINCE` in
  `src/adapters/workday.py`), so they are never marked as seen; non-Workday PC jobs (Google,
  Apple, RTX) older than the window ARE marked seen silently.
- Consequence (found 2026-12-09 by the audit): security jobs that were already open before the
  first PC run (2026-12-08 22:05 IST, git commit fa4e9fd) have never been sent. Example counts from the audit: HPE 29,
  NVIDIA 15, Intel 13, S&P Global 12, LSEG 11, FIS 11 India jobs of any age whose titles pass the rough security-title check (it also counts words like "network"), not all
  of which would pass the final rules. **Open decision for the owner: a one-time 14-day catch-up?**
- Pacing on the PC: 8 companies in parallel, 3 s between requests to the same Workday site,
  0.5 s across all sites, 12 min per company, 60 min for all Workday work (`workday.py`).
- Other PC tools: `validate_on_pc.bat` (test candidates), `find_companies_on_pc.bat` (guess job
  boards from names in `config/find_list.txt`), `detect_systems_on_pc.bat` (which job system a
  careers page uses, `config/detect_list.txt`), `audit_on_pc.bat` (why Workday companies show 0).
- Do not start a PC run around the GitHub run times: two runs saving at once can repeat a few alerts.

### What every run does (`src/main.py`)
1. Read each company (parallel; one failing company never stops the run).
2. Match (`src/matcher.py`), drop already-seen jobs (`state/seen_jobs.json`, kept 180 days,
   `RETENTION_DAYS` in `src/state.py`).
3. Send at most 60 new jobs per run (`report.max_jobs_per_run` in `config/settings.yaml`); the rest
   go next run. Jobs are marked seen only after Telegram (or email) accepted them.
4. Log sent jobs to `state/sent_log.jsonl`; the first run between 22:00 and 00:59 IST sends one
   daily-digest Excel of everything sent that day (`DIGEST_HOUR_IST`, `DIGEST_WINDOW_MIN`).
5. Health (`src/health.py`): Telegram warning, once a day per company, after 3 failed runs in a row
   or 6 runs in a row with 0 postings.
   **Known limitation:** for PC Workday companies "postings" = new India security-search results
   inside the time window, so 0 is often normal (see ISSUES_LOG #37). The 0-postings warning is
   therefore weak for them.

## 4. Readers (job systems supported)

`src/adapters/__init__.py`. Counts = enabled companies on `main`.

| `ats` | Count | How it reads | Notes |
|---|---|---|---|
| workday | 83 | `/wday/cxs/<tenant>/<site>/jobs` JSON + detail per shortlisted job | PC only (blocks GitHub). Uses the board's India filter when it has one (cached in `state/workday_facets.json`), searches `security`, `SOC`, `vulnerability`; without an India filter it searches 7 terms worldwide and filters by location text |
| greenhouse | 38 | public boards API | |
| sitemap | 18 | company careers-site sitemap.xml + job pages | Phenom/Radancy-style sites, Palo Alto, RTX |
| oracle | 14 | Oracle Recruiting Cloud REST (`recruitingCEJobRequisitions`) | India location id cached in `state/oracle_facets.json`; branded hosts resolved from the careers page |
| ashby | 14 | public job board API (GET) | |
| lever | 9 | public postings API | |
| smartrecruiters | 8 | public postings API, `country: in` filter supported | |
| eightfold | 6 | `/api/pcsx/search` | Microsoft, Qualcomm, Ericsson, Eaton, Lam, HP |
| successfactors | 5 | search-results table, or RSS feed when `sf_feed_locale` is set | ZF, Volvo, Alstom, TE (feed), Standard Chartered (feed) |
| jibe | 5 | `/api/jobs` | AMD, Schneider, PepsiCo, ICE, MSCI |
| avature | 3 | server-rendered SearchJobs pages + JobDetail pages | Siemens (also covers Siemens Energy), MetLife, Macquarie |
| amazon | 1 | amazon.jobs search JSON | |
| google, apple | 1 + 1 | their own careers pages (`src/adapters/bigtech.py`) | PC |

Adding a company = config only. Procedure: add it to `config/candidates.yaml` -> owner runs
`validate_on_pc.bat` (or the GitHub `validate` switch) -> if OK with titles that clearly belong to
that company, move it to `config/companies.yaml` in a PR.

## 5. Matching (summary; full rules in `REQUIREMENTS.md`)

- Keywords and product codes: `config/settings.yaml`, profile `cybersecurity`. A keyword in the
  TITLE always counts; in the DESCRIPTION it counts only when the title is a security role
  (phrases) or a technical role (product codes). `UVM` from a description also needs
  vulnerability/Zscaler/exposure-management wording (chip-design "UVM" false match, ISSUES_LOG #40).
- Rejected titles: `DEFAULT_EXCLUDE_TITLE_PATTERNS` in `src/matcher.py` (VP, Director, Executive,
  Head of, Chief, Principal, Distinguished, Fellow, sales roles, Solutions Engineer). Exception:
  at Macquarie "Executive" is a job grade, so it does not reject there (`_GRADE_EXECUTIVE_COMPANIES`);
  the 0-3 years check decides instead. "Executive Director" and "Account Executive" stay rejected.
- Rejected company: Zscaler.
- Location: India (any mode) or remote open to India/APAC/worldwide; ranking remote > region-unclear
  remote > hybrid > onsite.
- Experience: minimum required <= 3 years; no stated experience = kept, tagged "unspecified".
- Glassdoor >= 4.1: a rule in REQUIREMENTS.md, but **not enforced by the code and not recorded per
  company**. Whether each company was checked is not recorded anywhere (verified: no "glassdoor" in
  `src/` or `config/`).

## 6. Current state and open items (2026-12-10 00:40 IST)

1. Schedule test at 10:16 IST today (see §3). Owner checks the Actions tab.
2. Owner decision: one-time 14-day catch-up on the next PC run (§3)? Needs a small code change.
3. Qualys: its Workday India filter gives only 1 India job (audit). Not verified whether that is
   true or a wrong filter. Owner to open qualys.wd5.myworkdayjobs.com/Careers and filter India.
4. Health 0-postings warnings for PC Workday companies are misleading (ISSUES_LOG #37). Proposed fix:
   count India jobs seen before the date filter. Not built.
5. Parked companies, with reasons: `config/candidates.yaml` comments. Main ones: Dell (blocked on
   every route), IBM (empty page), Kyndryl (0 jobs on both Workday sites), Eli Lilly (sitemap 403),
   Goldman Sachs (robots.txt allows only /roles/ pages, no sitemap: respected), BMW (site hung 4 min),
   BNP Paribas (Access Denied), Lockheed Martin (0 India jobs), L3Harris (US clearance roles),
   John Deere (owner: ignore).
6. Companies whose job system is still unknown: Safran, Dassault Systemes, Daimler Truck, Cummins,
   Otis, Fidelity Investments, PIMCO, Nomura, Julius Baer, Carlyle, Raymond James, D. E. Shaw,
   Morningstar, SS&C, Cognizant, ADP, eBay, Vodafone, DXC, NatWest, HSBC, UBS. Taleo (Societe
   Generale, Mercedes-Benz) and BrassRing (Thermo Fisher, Edward Jones) have no reader.
7. Disabled in companies.yaml (10): Zscaler (excluded on purpose), Abnormal Security, Atlassian,
   Nutanix, HashiCorp, Rippling, Splunk (Cisco), Lacework (Fortinet), ServiceNow, Chargebee. Reasons
   are in comments next to each.
8. Other profiles (`data_engineering`, `software_engineering`) exist in settings.yaml but are not
   active (`active_profile: cybersecurity`).

## 7. Standing rules (from the owner; non-negotiable)

1. **No made-up facts.** Before saying how the bot behaves, read the code or a test in that session
   and name the file. Anything not checked is labelled "not checked". Build readers from real saved
   pages/responses, never from summaries.
2. **Never edit the cron lines** in `.github/workflows/scrape.yml`; only the owner commits them.
   Safest: AIs do not edit that file at all.
3. **Secrets:** the Telegram token never goes into any chat, file or commit. The repo is public.
4. No LinkedIn, nothing behind a login, respect robots.txt.
5. Glassdoor ratings from any AI are never accepted; the owner checks them himself.
6. Work flow: AI pushes a branch and opens a PR; the owner merges. Full tests must pass (Claude's
   workspace runs them on Python 3.13) and the code must also work on 3.11 (the PC has 3.11.8; GitHub
   uses 3.12; Claude's workspace has no pytest for 3.11, so there it is a compile check). Every
   behaviour change gets a test that fails on the old code.
7. Independent check: before a PR goes to the owner, a reviewer that did not write it (a separate
   Claude agent or ChatGPT, see `AGENTS.md`) checks every claim in the PR text against the code.
8. Brutally honest, plain English, ask before assuming. The owner is not a coder: give exact
   commands and click steps.

## 8. Commands the owner uses (Windows Command Prompt)

```
cd /d "X:\job sentinal\repo"
git pull
"X:\job sentinal\repo\scripts\pc\run_on_pc.bat"        (daily scan of the 86 PC companies)
"X:\job sentinal\repo\scripts\pc\validate_on_pc.bat"   (test config\candidates.yaml)
"X:\job sentinal\repo\scripts\pc\audit_on_pc.bat"      (why Workday companies show 0)
```
GitHub manual run: repo -> Actions -> Job Sentinel -> Run workflow.
