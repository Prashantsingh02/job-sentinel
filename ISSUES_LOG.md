# Issues log

Every problem found so far: what was seen, the cause, the fix, and where. Newest last.
PR numbers refer to github.com/Prashantsingh02/job-sentinel/pull/<n>. "Process" issues are
mistakes in how the work was done (by the AIs), kept here so they are not repeated.

| # | Date | What was seen | Cause | Fix / status | PR |
|---|---|---|---|---|---|
| 1 | 12-08 | The live bot was running from a friend's account; this repo had run twice in July and stopped | Repo was a copy; Actions disabled (`disabled_fork`) | Bot moved here, Actions enabled, seed run done, friend's copy stopped | 1 |
| 2 | 12-08 | Every job at a security company matched ("Account Executive", "VP") | Keywords matched anywhere in the description | Title-first matching, exclusions for senior and sales titles | 1 |
| 3 | 12-08 | US-only jobs sent ("USA - Remote", "Remote, U.S.") | Location filter only looked for "remote" | India / remote-open-to-India policy with region-lock detection | 1 |
| 4 | 12-08 | 9 duplicate alerts | Greenhouse location built from a Python set (random order) changed the job id | Stable id = company + ATS job id | 1 |
| 5 | 12-08 | Senior roles sent | Experience parser took the smallest number in the text | Parser reads the stated requirement, cap 0-3 years | 1 |
| 6 | 12-08 | Microsoft 0 jobs ever | Microsoft moved careers platform | Fixed later with the Eightfold reader | 41-42 |
| 7 | 12-08 | Dashboard never updated | `docs/index.html` never committed | Workflow commits it | 1 |
| 8 | 12-08 | Hundreds of HTTP 429 from Workday on GitHub | Workday rate-limits / blocks GitHub's servers | Throttle, then rotation, then all Workday moved to the owner's PC | 2, 6, 7, 12 |
| 9 | 12-08 | 26 companies broken (404 / 422 / 0 postings) | Wrong board names from earlier research | Paused; most replaced via finder/detector/validation | 2-4 |
| 10 | 12-08 | Ashby companies failed | Wrong HTTP method | Ashby uses GET | 5 |
| 11 | 12-08 | Palo Alto sitemap failed to parse | Byte-order mark at file start decoded as latin-1 | `_decode_text` strips BOM, defaults to UTF-8 | 9 |
| 12 | 12-08 | Workday's own siteMap.xml also blocked from GitHub; max 100 jobs | Same GitHub blocking | Dropped; PC route instead | 11-12 |
| 13 | 12-08 | GitHub scheduled runs never started (manual runs work) | Unconfirmed. First theory (":30" minute) was wrong. Current theory: the cron lines were last committed under an author with no GitHub account | Owner re-committed the cron himself (db2592d, 12-09 22:01 IST). Test: 10:16 IST 12-10. Rule: AIs never edit the cron lines | 15, db2592d |
| 14 | 12-08 | `run_on_pc.bat` printed "Saved" although the push had failed | Script did not check git errors; cause of the failure was a stale 2022 Windows credential | Each git step checked; success only if GitHub has the commit. Owner removed the old credential and signed in again | 15 |
| 15 | 12-08 | First PC run took ~2 hours | One request at a time, all postings opened | Per-site parallel pacing, India filter, date skip: ~77 companies in ~4.5 min | 16 |
| 16 | 12-08 | CVS run crashed on one job page | HTTP 410 for a removed job treated as fatal | All 4xx are per-page errors | 24 |
| 17 | 12-08 | Oracle companies at first not readable | No reader | Oracle Recruiting Cloud reader + branded-host lookup | 21-22 |
| 18 | 12-08 | Dell: every route blocked (Workday 422, Oracle refuses feed, sitemap 403) | Site blocks automated tools | Parked | 23, 25, 26 |
| 19 | 12-08 | Finder matched the wrong companies ("applied", "analog", "apollo" on Ashby; "clearwater" on Greenhouse) | Name guessing collides with other firms | Rejected by checking sample titles; rule: titles must clearly belong to the company | (finder from 17) |
| 20 | 12-08 | Finder dropped "ag"/"se" name parts; Workday path "001" broke YAML | Stop-word list; unquoted number | Fixed | not recorded |
| 21 | 12-09 | Fortinet and Uber: 0 jobs | Old cached Oracle marker "none" sent as `locationId=none` | Only numeric cached ids are used | 35 |
| 22 | 12-09 | `oracle.py` broke on the owner's Python 3.11 | Used a 3.12-only f-string form | Rewritten; code is now also compile-checked on 3.11 before each PR | not recorded |
| 23 | 12-09 | Avature (Siemens) 0 jobs | Reader built from a web page SUMMARY, not the real page: wrong page size (6/page), location far from title, wrong layout | Rebuilt from the real saved Siemens page | 32 |
| 24 | 12-09 | MetLife 0 jobs | "<term> India" search returns nothing there | Falls back to plain search | 33 |
| 25 | 12-09 | Macquarie links not read | Different link format (`JobDetail?jobId=`) and paging parameters | Both formats + job paging supported | 48 |
| 26 | 12-09 | TE, Standard Chartered: no job table | Their SuccessFactors sites only offer an RSS feed | Feed mode (`sf_feed_locale`), India only | 48 |
| 27 | 12-09 | MSCI `/api/jobs` 404 | Real Jibe site is msci.jibeapply.com | Correct host | 48 |
| 28 | 12-09 | Goldman Sachs | robots.txt allows only /roles/ pages, no sitemap | Parked to respect robots.txt | 47 |
| 29 | 12-09 | BMW site hung 4 min; BNP "Access Denied"; IBM empty page; Kyndryl 0; Eli Lilly 403 | Various blocks / unknown | Parked (see candidates.yaml) | 31, 34, 47, 48 |
| 30 | 12-09 | Gemini failed a 50-company research batch | Tool limits | Gemini only for light tasks | - |
| 31 | 12-09 | `companies:` key duplicated in candidates.yaml | Editing error | Repaired; `test_validate.py` checks the file | not recorded |
| 32 | 12-09 | 60+ Workday companies showed "0 postings" every PC run | Mostly NOT broken: for Workday, "postings" = NEW India security-search results inside the PC time window (audit 12-09: readers do find India jobs, e.g. Visa 92, Deutsche Bank 340) | Explained; audit tool added (`audit_on_pc.bat`). Label still misleading, see #37 | 50 |
| 33 | 12-09 | Jobs at offices named by code ("BLR-EGL") dropped | Location text re-checked even when Workday's India filter was on (audit: FIS 6, LSEG 10 jobs affected) | Location text not re-checked when the India filter is on | 50 |
| 34 | 12-09 | Workday searches stopped after 40 results | Workday gives the total only on page 1; later pages say 0 | Total remembered from page 1 (test reproduces it; the Workday behaviour itself is from public reports, not re-checked live) | 50 |
| 35 | 12-09 | Security jobs open before the first PC run never sent (audit: HPE 29, NVIDIA 15, Intel 13 India jobs of any age passing the rough security-title check) | PC window = since last PC run; first run looked back 1 day | **OPEN**: owner to decide on a one-time 14-day catch-up | - |
| 36 | 12-09 | Macquarie "Executive \| Application Security Engineer" rejected | "Executive" is a job grade at Macquarie (roles ask 3-9 yrs) | Not rejected at Macquarie; 0-3 years check decides | 50 |
| 37 | 12-09 | Health "0 postings" warnings for PC Workday companies are not meaningful | See #32 | **OPEN**: count India jobs before the date filter | - |
| 38 | 12-09 | Qualys: Workday India filter shows 1 India job | Not verified (true or wrong filter) | **OPEN**: owner to check the site | - |
| 39 | 12-09 | Accenture "Security Architect" appeared 3 times | Not a bug: 3 different jobs (Bengaluru, Mumbai, Hyderabad) | None needed | - |
| 40 | 12-09 | Google "Silicon Engineering Intern, PhD" sent | "UVM" in chip design = Universal Verification Methodology, matched product code UVM | UVM from a description needs vulnerability/Zscaler wording | 51 |
| P1 | 12-08 | Process: "judge the 18:00/22:00 runs" advised when the schedule had never fired | Claimed without checking run history | Rule: check before stating | - |
| P2 | 12-09 | Process: Avature reader built from a page summary | Did not use the raw page | Rule: build from real saved pages | 32 |
| P3 | 12-09 | Process: told the owner the first PC run looked back 14 days (it was 1) | Described the design from memory instead of reading `pc_cutoff` | Rule: read the code and name the file before describing behaviour; independent reviewer per PR | - |
| P4 | 12-09 | Process: "0 postings" reported for 2 days without questioning it | Label not checked against what the reader counts | Audit tool; health limitation documented | 50 |
