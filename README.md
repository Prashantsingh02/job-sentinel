# Job Sentinel 🛡️

A zero-cost, production-grade job-hunting agent. Runs **4× daily** (scheduled 10:15 / 14:15 / 18:15 / 22:15 IST; GitHub often starts them late, see `HANDOFF.md`) on GitHub Actions plus a daily run on the owner's PC, scans the career pages of 205 companies, filters for **cybersecurity roles** (ZIA, ZPA, Zscaler, Avalor, EDR, network security, security architect, …) with **0–3 years** experience (`max_experience_years` in `config/settings.yaml`) located in **India (any mode)** or **remote-open-to-India/worldwide**, and pushes every *new* job — with its direct apply link — to your **Telegram** the moment it appears.

**Cost: ₹0. Forever.** No servers, no credit card. GitHub Actions is free on public repos, Telegram bots are free.

**Want your own copy for a different job family** (e.g. software development)? Follow
[`NEW_OWNER_SETUP.md`](NEW_OWNER_SETUP.md): it is written so ChatGPT can walk you through it.

---

## How it works (architecture)

```
GitHub Actions cron (4× daily, UTC-shifted to IST)
        │
        ▼
src/main.py ── ThreadPool ──► ATS adapters (parallel, isolated per company)
        │                      ├─ Greenhouse  boards-api.greenhouse.io   (JSON)
        │                      ├─ Lever       api.lever.co               (JSON)
        │                      ├─ Ashby       api.ashbyhq.com            (JSON)
        │                      ├─ SmartRecruiters api.smartrecruiters.com(JSON, paginated)
        │                      ├─ Workday     <host>/wday/cxs/…          (JSON, paginated)
        │                      ├─ Amazon      amazon.jobs/search.json     (custom big-tech)
        │                      └─ Microsoft   gcsservices.careers.microsoft.com (custom big-tech)
        ▼
Matcher: keywords (word-boundary safe) → location policy → experience parser (≤ max_experience_years, 3 today)
        ▼
SeenStore (state/seen_jobs.json, committed back to repo) → only NEW jobs pass
        ▼
Notifier: Telegram (chunked, HTML-escaped) + optional email fallback
        ▼
tracker.xlsx (Applied? dropdown, your edits preserved) + docs/index.html (GitHub Pages dashboard)
```

**Why ATS APIs instead of HTML scraping?** ~90% of tech companies host jobs on one of five ATS platforms, each with a stable public JSON endpoint. HTML scraping breaks every redesign; these APIs don't. One adapter unlocks *every* company on that platform — so adding a company is 3 lines of YAML, not new code.

---

## Setup (10 minutes, one time)

### 1. Create the Telegram bot
1. In Telegram, message **@BotFather** → `/newbot` → follow prompts → copy the **bot token**.
2. Message **your new bot** anything (e.g., "hi") — this opens the chat.
3. Get your chat id: open `https://api.telegram.org/bot<TOKEN>/getUpdates` in a browser and copy `"chat":{"id": <NUMBER>}`.

### 2. Create the repo
```bash
# from this folder
git init && git add -A && git commit -m "Job Sentinel v1"
gh repo create job-sentinel --public --source . --push
# (or create a repo on github.com and `git remote add origin … && git push`)
```
> Public repo = unlimited free Actions minutes. Private also works (2,000 free min/month; each run takes ~3–5 min, ~600 min/month — still free).

### 3. Add secrets
Repo → **Settings → Secrets and variables → Actions → New repository secret**:

| Secret | Value |
|---|---|
| `TELEGRAM_BOT_TOKEN` | from BotFather |
| `TELEGRAM_CHAT_ID` | from getUpdates |
| `SMTP_HOST` / `SMTP_PORT` / `SMTP_USER` / `SMTP_PASS` / `EMAIL_TO` | *(optional email fallback: only jobs Telegram could not deliver; set variable `EMAIL_MODE=always` to get every job by email too — e.g. Gmail with an App Password)* |

### 4. (Optional, recommended) Turn on the phone dashboard
Repo → **Settings → Pages → Source: Deploy from a branch → Branch: main, folder: /docs → Save.**
In ~1 minute you get `https://<your-username>.github.io/job-sentinel/` — a searchable, mobile-friendly board of every tracked job with apply links and Applied/Pending badges. (Public URL — it contains only public job links, nothing personal. Skip this step if you prefer.)

### 5. Validate the company list, then launch
```bash
pip install -r requirements.txt
python scripts/validate_companies.py   # fixes wrong ATS slugs BEFORE going live
python -m src.main --dry-run           # see matches locally, nothing sent
```
Then repo → **Actions → Job Sentinel → Run workflow** for the first live run. After that it runs itself 4× daily.

> ⚠️ First run notifies *everything* currently open that matches (could be 30–60 jobs, capped at 60/run). Every later run sends only what's new.

---

## Your Excel tracker (`tracker.xlsx`)

Every run, the bot appends new jobs to **`tracker.xlsx`** in the repo root:

| Job ID | Date Found | Company | Position (clickable link) | Location | Experience | Matched Keywords | **Applied?** | Applied Date | Notes | Link |
|---|---|---|---|---|---|---|---|---|---|---|

- **Applied?** is a **Yes/No dropdown**; picking **Yes turns the whole row green**.
- A **Summary sheet** live-counts Total / Applied / Pending with Excel formulas.
- **Your edits are sacred**: the bot merges by Job ID — your Yes/No, dates, and notes survive every update. Rows you delete stay deleted.
- Newest jobs always appear **on top**.

**Decided 2026-12-08: the bot is the ONLY writer of `tracker.xlsx` in the repo.** Don't edit and push it.
Excel files can't be merged, so a human edit pushed while the bot is saving can make the bot's save fail,
and a failed save means repeat alerts next run.
To track applications: use the **daily digest Excel** the bot sends to Telegram at the 22:00 IST run
(every job sent that day, remote first), or download `tracker.xlsx` and keep your own copy on your computer.

## Day-2 operations

**Add a company** — edit `config/companies.yaml`:
```yaml
  - name: SomeCompany
    ats: greenhouse        # find the ATS from their careers URL (see file header)
    slug: somecompany
```
Then run `python scripts/validate_companies.py`. That's the whole change.

**Change roles later (data engineer, SWE, …)** — `config/settings.yaml` already contains ready-made `data_engineering` and `software_engineering` profiles. Flip `active_profile`, or run a second profile in the same workflow by adding a step: `python -m src.main --profile data_engineering`.

**Change schedule** — edit the cron lines in `.github/workflows/scrape.yml` (GitHub cron is **UTC**; IST = UTC+5:30).

**Pause a company** — add `enabled: false` to its YAML entry.

**A company went silent?** — its slug probably changed (ATS migration). `validate_companies.py` finds it in seconds; the run summary in Actions logs also lists per-company failures.

---

## Reliability & edge cases (what's engineered in)

| Concern | Handling |
|---|---|
| One company's API breaks | Per-company isolation — logged & reported, run continues |
| Rate limits / flaky networks | Retries with exponential backoff + jitter; `Retry-After` honored; per-host politeness delay; hard timeouts |
| Duplicate notifications | SHA-256 fingerprint per job (ATS id + title + location) stored in `state/seen_jobs.json`, committed atomically back to the repo |
| Telegram outage | Jobs are marked "seen" **only after** delivery succeeds → automatic retry next run (at-least-once delivery). If a batch fails halfway, only the jobs that did not arrive are retried; a message Telegram can't parse is resent as plain text |
| Telegram 4096-char limit | Messages chunked on job boundaries; titles HTML-escaped |
| "Remote (US only)" traps | Region-lock detection: global/APAC/India remote passes, US/EMEA/LATAM-locked remote is rejected |
| "8+ years" senior roles | Experience parser reads ranges, "X+", "minimum of X", "Years of experience: X", spelled-out numbers and bullets under a Requirements header; ignores "preferred" numbers and sentences about the company ("over 20 years of experience, Acme is…"); takes the largest requirement, keeps ≤ max_experience_years |
| robots.txt | Before the bot opens a single job's page (job-page reader, sitemap, Avature, SuccessFactors), it checks that site's robots.txt (`src/robots.py`). The only stop is a robots.txt that exists and forbids the page; missing or unreachable robots.txt = page opened (owner, 2026-12-10). A forbidden page means the job is judged on the board's text alone: it is still sent if its title matches, but a job whose keyword was only on its own page (e.g. "Network Engineer" whose page mentions ZPA) is missed, and an Avature "Multiple Locations" job is dropped (its page is needed to see whether India is one of the places) |
| Unstated experience | If the board gave little text, the bot opens the job page (schema.org JobPosting, else page text) and judges again (`src/enrich.py`), only if that site's robots.txt allows it (missing or unreachable robots.txt = no rules, page opened; Crawl-delay up to 10 s respected). Still unstated: kept and tagged `unspecified`; senior-sounding titles (Senior, Sr., Lead, Expert, Staff, …) are kept and tagged `senior-sounding title — verify`. Only REQUIRED years can reject a job: "preferred" years are shown in the note, never used to reject. Titles with Manager or Tech Lead are rejected (owner, 2026-12-10) |
| Reposts | Same company + title already sent in the last 30 days is held back only if every city in the new posting was already sent; any new city is sent. Copies in several cities in one run become one alert listing every city (`src/dedupe.py`) |
| Pentesting / offensive roles | Not sent: penetration test(er/ing), pentest, VAPT, ethical hacking, red team, offensive security, bug bounty |
| Boards that find nothing | The 22:00 IST digest has a **Company health** sheet: companies with 0 postings for 6+ runs, failing 3+ runs, or never listing a job. Counts what the board listed, before the date filter (for Workday: India results where the board has an India filter, otherwise worldwide)s |
| False keyword hits | Word-boundary regex — `EDR` never matches inside "redraw", `ZIA` never inside other words |
| Runaway pagination | Hard page caps on SmartRecruiters/Workday |
| Concurrent runs racing on state | Actions `concurrency` group + rebase-before-push; the PC and GitHub runs' `seen_jobs.json`, `sent_log.jsonl` and `tracker.xlsx` are merged by `scripts/merge_state.py` (a git merge driver, see `.gitattributes`) instead of one side overwriting the other |
| Notification floods | 60 jobs/run cap; overflow rolls to the next run |
| State file growing forever | 180-day pruning on every save |
| Total systemic failure | Non-zero exit (→ red ❌ + GitHub email) only if >50% of companies fail |

**Tests:** `python -m pytest tests/ -v` — 460+ tests covering the riskiest logic (keyword boundaries, location policy, experience parsing, delivery, state merging). `tests/test_regressions.py` holds one test per bug fixed in the 2026-12 audit; `tests/test_requests_2026_12_09.py` covers the 2026-12-09 requests (pentest, senior titles, job-page reading, reposts, company health).

---

## Legal & etiquette
This reads the same public JSON endpoints each company's own careers page calls, at low volume (4 polite runs/day with delays and backoff). Don't lower the politeness delays or add hundreds of companies to a single run without spreading schedules.

## Roadmap ideas
- Per-profile Telegram channels (security vs data-eng feeds)
- A daily HTML digest artifact
- LinkedIn/Naukri aggregator adapters (they require auth/ToS review — deliberately excluded from v1)
- An LLM re-ranking pass (Claude API) to score description fit against your resume
