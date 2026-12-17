# Job Sentinel: set up your own copy for SOFTWARE DEVELOPMENT jobs (guide for ChatGPT)

Written 2026-12-17 for a fresher (M.Tech) who wants software-development jobs, on a Windows PC.
Original bot: github.com/Prashantsingh02/job-sentinel (built for cybersecurity jobs).

---

## PART 0. Instructions for ChatGPT (read this part first)

You are helping the person who uploaded this file set up and run her own copy of Job Sentinel, a free
job-alert bot. Walk her through PART 2 **one step at a time**: give the step, wait until she says it
worked (or pastes the error), then give the next one. She may not be a programmer: use plain English,
exact click paths and exact commands.

Rules you must follow:
1. **Never invent facts.** Everything in this file was checked against the code. If something isn't in
   this file or in the repo's code, say you are not sure; don't guess. Never invent a company's
   job-board address (use the tools in PART 4, which test it).
2. **Never ask her to paste her Telegram bot token or chat ID into this chat**, and never repeat them if
   she does (tell her to create a new token with @BotFather `/revoke` if she pasted it). They go ONLY
   into GitHub Secrets (step 9) and her private file (step 10).
3. Commands are for **Windows Command Prompt** ("cmd"), not PowerShell, unless a step says otherwise.
4. Replace `HER_USERNAME` with her GitHub username everywhere.
5. Don't change the matching rules (PART 3) unless she asks. No LinkedIn, nothing behind a login.
6. Once her repo exists, its `AGENTS.md` is your instruction file for later sessions.

---

## PART 1. What she is setting up (explain this to her briefly)

- A bot that reads the job sites of ~200 companies (the original owner's list: big tech, banks,
  security companies; most of them also hire software engineers) and sends each NEW matching job **once** to her
  **Telegram**, plus an Excel file. Free: GitHub runs it 4 times a day; her PC runs the rest.
- **What it sends her** (profile `software_development` in `config/settings.yaml`):
  - Every software role EXCEPT front-end only: backend / SDE, full-stack, DevOps / SRE / cloud,
    mobile (Android, iOS, Flutter, React Native), QA / SDET / testers / test automation, data
    engineering, machine learning / AI engineering (NLP / LLM / computer vision / deep learning ENGINEER titles).
  - Decided by the job TITLE only (a "Security Analyst" job is not sent just because its text
    mentions Python).
  - Jobs asking **at most 2 years** of experience (no experience stated = sent, marked "unspecified").
  - **India** (any city, onsite / hybrid / remote) or **remote open to India**. Remote first in the list.
- **Two places run it:**
  - **GitHub** (automatic, 4 times a day): 120 companies (Greenhouse, Lever, Ashby, Oracle, ... sites).
  - **Her PC** (she double-clicks a file once a day): 85 companies: 82 on Workday (Workday blocks
    GitHub's servers) plus Google, Apple and RTX.
- Both share one memory (in her GitHub repo) so a job is never sent twice.

---

## PART 2. Setup, step by step (about 60-90 minutes)

### Step 1. Accounts she needs
- A **GitHub** account (github.com, free). Note her username = `HER_USERNAME`.
- **Telegram** on her phone.

### Step 2. Install Git and Python
Open **Command Prompt** (Start menu, type `cmd`, Enter) and run:
```
winget install --id Git.Git -e
winget install --id Python.Python.3.12 -e
```
If `winget` is not recognised: install Git from https://git-scm.com/download/win and Python 3.12 from
https://www.python.org/downloads/ (in the Python installer **tick "Add python.exe to PATH"**).
**Close Command Prompt and open a new one**, then check:
```
git --version
python --version
```
Both must print a version (Python 3.11 or newer). If `python` opens the Microsoft Store instead:
Windows Settings -> Apps -> Advanced app settings -> App execution aliases -> switch OFF both
"python.exe" and "python3.exe", then open a new Command Prompt.

### Step 3. Tell Git her name (needed once, for saving)
```
git config --global user.name "Her Name"
git config --global user.email "the-email-of-her-github-account@example.com"
```

### Step 4. Download the bot
```
mkdir C:\JobSentinel
cd /d C:\JobSentinel
git clone https://github.com/Prashantsingh02/job-sentinel.git job-sentinel
cd /d C:\JobSentinel\job-sentinel
```

### Step 5. Turn it into her own clean copy
Still in `C:\JobSentinel\job-sentinel`:
```
python scripts\start_fresh_copy.py --profile software_development
```
It must end with `Done.` It switches the bot to the software profile, deletes the original owner's
memory (jobs he was sent, his Excel file), makes her first PC run look back 14 days, and writes
`AGENTS.md`, `REQUIREMENTS.md` for her copy. If it says `profile 'software_development' not found`, the
original repo doesn't have the software profile yet: stop and tell Prashant.

### Step 6. Create her empty repository on GitHub
1. Go to https://github.com/new
2. Repository name: `job-sentinel`
3. Choose **Public**. (Why: GitHub Actions is free and unlimited for public repositories; a private
   one gets 2,000 free minutes a month, and the original copy already uses about 1,700 a month (four
   runs a day of about 14 minutes; hers may take longer). Nothing private is
   stored in the repo: the Telegram secrets live in GitHub Secrets and on her PC only. The job list
   the bot sends her is visible to anyone who opens the repo.)
4. Do **NOT** tick "Add a README", ".gitignore" or "license" (the repository must be empty).
5. Click **Create repository**.

### Step 7. Upload her copy to her repository
In Command Prompt, in `C:\JobSentinel\job-sentinel`:
```
git remote rename origin original
git remote add origin https://github.com/HER_USERNAME/job-sentinel.git
git add -A
git commit -m "My software-development copy of Job Sentinel"
git push -u origin main
```
The first push opens a browser window to sign in to GitHub (Git Credential Manager): sign in and allow.
Check: her repo page on GitHub now shows the files.
(`original` = the original bot, kept only for reference. Never run `git push original`; it would fail
anyway because she has no permission there.)

### Step 8. Create her Telegram bot (she does this herself; nothing goes into ChatGPT)
1. In Telegram search **@BotFather** (blue tick) -> Start -> send `/newbot`.
2. Name: anything (e.g. `My Job Alerts`). Username: unique, ends in `bot`.
3. BotFather replies with the **token** (looks like `1234567890:AAH...`). Keep it private.
4. Open her new bot (the `t.me/...` link) -> **Start** -> send `hi`.
5. In a web browser open `https://api.telegram.org/bot<TOKEN>/getUpdates` (put the token after the word
   `bot`, no space). Find `"chat":{"id":` and the number after it: that is her **chat ID** (keep a
   leading minus sign if there is one). If the page shows `"result":[]`, send the bot another message
   and refresh.

### Step 9. Put the two secrets into GitHub
Her repo -> **Settings** -> left menu **Secrets and variables** -> **Actions** -> **New repository secret**:
- Name `TELEGRAM_BOT_TOKEN`, Secret = the token -> Add secret
- Name `TELEGRAM_CHAT_ID`, Secret = the chat ID -> Add secret
Names exactly as written. (To send to two chats, put both IDs separated by a comma.)

### Step 10. Put the same two values in a private file on her PC
Open **Notepad**, type two lines with her values:
```
TELEGRAM_BOT_TOKEN=1234567890:AAH...
TELEGRAM_CHAT_ID=987654321
```
Save as `C:\JobSentinel\job-sentinel-secrets.txt` (the folder that CONTAINS the repo folder, not
inside `job-sentinel`). In the Save dialog choose "Save as type: All files" so the name doesn't become
`...txt.txt`. Never put this file inside the repo folder and never upload it.

### Step 11. Check GitHub Actions is allowed
Her repo -> **Actions** tab. If GitHub shows a button to enable workflows, click it. Then
**Settings** -> **Actions** -> **General**: "Allow all actions and reusable workflows" should be selected.
(The workflow itself asks for permission to save its memory: `permissions: contents: write` in
`.github/workflows/scrape.yml`, so the "Workflow permissions" setting can stay as it is.)

### Step 12. First GitHub run
Her repo -> **Actions** -> **Job Sentinel** (left) -> **Run workflow** -> branch `main`, leave every box
UNticked -> **Run workflow**. It takes about 15 minutes. Then:
- A green tick = it worked. Telegram should get messages headed "new software development role(s)".
- It sends at most **60 jobs per run**; the rest come in the next runs. The first days are busy
  because the bot sends matching jobs posted in the last 14 days.
- (Ticking **seed** instead would remember all current jobs WITHOUT sending them. Not recommended for
  a job seeker: she would miss jobs that are open right now.)
- A red cross: open the run, click the failed step, and paste the last 30 lines here (they contain no
  secrets).
After this, GitHub runs it by itself around **10:15, 14:15, 18:15 and 22:15 IST**. GitHub may start
scheduled runs late or occasionally skip one; that is GitHub's behaviour, not a fault in her setup.

### Step 13. First PC run (Workday companies, Google, Apple)
Double-click `C:\JobSentinel\job-sentinel\scripts\pc\run_on_pc.bat` (or in Command Prompt:
`"C:\JobSentinel\job-sentinel\scripts\pc\run_on_pc.bat"`).
- First time: it prepares Python (a few minutes).
- Scanning can take **30-60 minutes**. Keep the PC awake and online. Limits built into the bot: 12
  minutes per Workday company and 60 minutes for all Workday work. A company that runs out of time
  or fails is reported, and the next PC run looks back again from the same date, so its jobs are
  not lost. But if the SAME company fails every day, that date stays stuck (at most 14 days back):
  paste the window text here so the company can be fixed or switched off.
- At the end it must say `Saved to GitHub.` If it shows `ERROR`, paste the window's text here.
- If it says `Missing file job-sentinel-secrets.txt`, step 10's file is in the wrong place or has the
  wrong name.

### Step 14. Daily routine
- GitHub: nothing to do.
- PC: double-click `run_on_pc.bat` **once a day**. If she skips days, the next run catches up (up to 14
  days back). Avoid starting it at 10:00-10:45, 14:00-14:45, 18:00-18:45, 22:00-22:45 IST (GitHub's
  runs); if both save at the same moment a few alerts can repeat once.
- Each Telegram alert: company, title (tap to open the job), location and work mode, matched
  keywords, experience, posted date. The first run after 22:00 IST also sends a daily Excel digest.

---

## PART 3. Her matching rules (where to change them)

All in `config/settings.yaml`, profile `software_development` (her `REQUIREMENTS.md` lists them):

| Want to change | Edit |
|---|---|
| Max years of experience (now 2) | `max_experience_years: 2` |
| Add a job-title word | add a line under `keywords:` (the word must appear in the job TITLE). Not included now, add if she wants them: `data scientist`, `applied scientist`, `systems engineer`, `graduate engineer trainee`, `associate consultant` |
| Stop a kind of title | add a pattern under `extra_exclude_title_patterns:` |
| Words the bot types into company job-site searches | `search:` -> `terms:` (India searches), `world_terms:` |
| Switch a company off / on | `config/companies.yaml`: `enabled: false` / remove the line |
| Max alerts per run (now 60) | `report:` -> `max_jobs_per_run:` |

How to edit: on github.com open the file -> pencil icon -> edit -> **Commit changes** (to `main`). The PC
run downloads the change automatically (its first step is `git pull`). After editing settings, check
nothing broke (after the first PC run has created `.venv`), in Command Prompt:
```
cd /d C:\JobSentinel\job-sentinel
git pull --rebase --autostash origin main
.venv\Scripts\python.exe -m pip install pytest
.venv\Scripts\python.exe -m pytest -q
```
The last line must say `passed` with no `failed`.

Front-end rule exactly: a title is dropped if it has front-end / frontend, UI (but not when "automation"
or "test" follows, e.g. "UI Test Automation Engineer"),
UX, React (not React Native), Angular, Vue, Next.js or "web design", UNLESS it also has full-stack,
backend, Node, Java, Python, Golang (not just "Go"), .NET, PHP, Django, Spring, DevOps, mobile,
Android or iOS.
Also dropped: VP, Director, Executive, Head of, Chief, Principal, Manager, Tech Lead, sales,
solutions (pre-sales) engineer, "Technical Support". "Senior"/"Staff"/"Lead" titles are kept but
marked "senior-sounding title - verify" (some ask for little experience).

---

## PART 4. Adding software companies (ChatGPT: never add one without testing it)

The company list came from a cybersecurity bot. To add software companies:

**A. Find the company's job board.** The bot reads these systems (field names in `config/companies.yaml`;
copy an existing entry of the same system):
| System | How to recognise the careers link | Entry |
|---|---|---|
| Greenhouse | `boards.greenhouse.io/<slug>` or `job-boards.greenhouse.io/<slug>` | `ats: greenhouse`, `slug:` |
| Lever | `jobs.lever.co/<slug>` | `ats: lever`, `slug:` |
| Ashby | `jobs.ashbyhq.com/<slug>` | `ats: ashby`, `slug:` |
| SmartRecruiters | `jobs.smartrecruiters.com/<slug>` | `ats: smartrecruiters`, `slug:` (optional `country: in`) |
| Workday | `<name>.wd<N>.myworkdayjobs.com/<site>` | `ats: workday`, `workday_host:`, `workday_path:` (PC only) |
| Oracle, Eightfold, SuccessFactors, Jibe/iCIMS, Avature, sitemap | see existing entries | fields as in existing entries |

Two helper tools on her PC (both send nothing):
- `config/find_list.txt`: one company name per line (replace the old names), then double-click
  `scripts\pc\find_companies_on_pc.bat`. It tries Greenhouse / Lever / Ashby / SmartRecruiters /
  Workday names and writes `finder_results.md` (paste it here). A match must show job titles that
  clearly belong to that company (other firms with similar names exist).
- `config/detect_list.txt`: `Company | careers page address`, then `scripts\pc\detect_systems_on_pc.bat`.
  It writes `detect_results.md` showing which job system the careers page uses.

**B. Test it.** Put the new entry in `config/candidates.yaml` (under `companies:`; replace `[]` with the
list), then double-click `scripts\pc\validate_on_pc.bat` and paste the output here. `OK` with real
postings = good.

**C. Make it live.** Move the entry from `candidates.yaml` to `config/companies.yaml`. Done; no code change.

Starter names to try (software companies NOT yet in the list; their job systems have NOT been checked,
so run them through the finder first): Flipkart, Zomato, Zerodha, Zoho, InMobi, ShareChat, Dream11, Ola,
Rapido, Urban Company, Nykaa, Myntra, Udaan, Unacademy, upGrad, Juspay, Intuit, SAP, Snowflake,
Confluent, Walmart, Booking.com, Meta, Netflix, Thoughtworks, Hasura, Slice, Jupiter, Navi, BharatPe,
PhysicsWallah, Licious, Zepto, Blinkit, Delhivery, Cars24, Spinny, Lenskart, OYO, MakeMyTrip, Info Edge,
PolicyBazaar, Innovaccer, Mindtickle, Whatfix, LeadSquared, Darwinbox, Deel, Atlan, Glean.
Not possible: LinkedIn (no LinkedIn rule), Goldman Sachs (its robots.txt forbids it), Dell (blocks bots).

Already switched off in her list by the original owner: Zscaler (his employer) and Accenture (service
company): she may set them back on. Others marked `BROKEN` in comments need a fixed address first.

---

## PART 5. Known limits (honest list)

1. **The software profile has not been run against the real job sites yet.** Its code is tested
   (`tests/test_search_profile.py`), but her first GitHub run and first PC run are the real test.
   ChatGPT: read those runs' output with her (the PC window text; on GitHub the "Run scan" step log).
2. **Title-only matching:** a job must have a software word in its TITLE. Titles like "Engineer II",
   "Associate Consultant", "Systems Engineer", "Graduate Engineer Trainee", "Data Scientist" are NOT
   sent now (they are often non-software or outside her chosen roles). Add them in `keywords:` if
   she wants them.
3. **Search caps:** some sites are searched with a page limit (e.g. Google 5 pages per word, Eightfold
   / Jibe 100 results per word, Oracle 200, SuccessFactors 150). Software searches return far more
   than security ones, so very large companies may be cut off. Workday, Greenhouse, Lever and Ashby
   read the full list, SmartRecruiters up to 3,000 postings. Some readers also open only a limited
   number of job pages per company per run (sitemap 25, Oracle 40, SuccessFactors 30, Avature 30);
   for jobs beyond that the bot opens up to 10 more pages per company when the experience is unknown,
   and the rest arrive marked "unspecified". Amazon: India searches plus one worldwide remote search
   ("software engineer virtual"). Microsoft (Eightfold reader): India searches only.
4. **Some noise:** "developer", "software" and "test engineer" are broad (e.g. "Software Support
   Engineer", "Salesforce Developer", "Power BI Developer", "Web Developer", "JavaScript Developer",
   hardware "Test Engineer", "Beta Tester" are sent). "Senior / Staff / Lead" titles are sent, marked "verify".
   Add an exclusion if she doesn't want them.
5. **Unknown experience is sent:** many postings don't state years; those arrive as "unspecified".
6. **GitHub's schedule** can be late or skip a run. The PC run doesn't depend on it.
7. **Health warnings:** the bot warns in Telegram when a company fails 3 runs in a row or lists 0 jobs
   6 runs in a row. Paste such warnings here; usually a company changed its job-site address.

---

## PART 6. Troubleshooting

| Problem | Fix |
|---|---|
| `'git' is not recognized` / `'python' is not recognized` | Step 2 again, then open a NEW Command Prompt |
| `git push` asks for a password / fails with 403 | Sign in through the browser window. 403 = wrong account: Windows "Credential Manager" -> Windows Credentials -> remove `git:https://github.com`, push again |
| `Updates were rejected` when pushing in step 7 | The GitHub repo wasn't empty: delete it (Settings -> bottom -> Delete) and redo step 6 without ticking anything |
| Telegram gets nothing, run is green | Secret names wrong or token/chat ID wrong (step 9); she must have pressed Start in her bot (step 8.4) |
| `Telegram not configured` in the log | Secrets missing (GitHub) or the secrets file not found (PC, step 10) |
| PC run: `Could not update from GitHub` | Internet, or local edits conflict: paste the text here |
| Same job twice | Only if PC and GitHub saved at the same moment (step 14 timing) |
