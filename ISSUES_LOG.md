# Issues log

Every problem found so far: what was seen, the cause, the fix, and where. Newest last. Last updated 2026-12-11.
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
| 13 | 12-08 | GitHub scheduled runs never started (manual runs work) | Unconfirmed. ":30" theory was wrong; "author with no GitHub account" theory also unproven (see P5) | Schedule now fires (first 12-10 11:58 IST) but late and not every slot: see #58. Rule: only the owner edits `scrape.yml` | 15, db2592d |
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
| 37 | 12-09 | Health "0 postings" warnings for PC Workday companies are not meaningful | See #32 | Fixed: health counts the search results the board listed, before the date filter (`note_listed` in `src/adapters/workday.py`): India results, or worldwide for the 8 boards without an India filter | 52 |
| 38 | 12-09 | Qualys: Workday India filter shows 1 India job (0 by 12-20; owner sees 159 under "Pune") | Filter saved 12-08 by old code that took only an option named exactly "India"; Qualys lists offices, and "Pune" is a separate one | Filter = "India" + every India place in the same list; an old "locations" filter (only Qualys) is found again once on the next PC run; old country filters (20) kept | 59 |
| 39 | 12-09 | Accenture "Security Architect" appeared 3 times | Not a bug: 3 different jobs (Bengaluru, Mumbai, Hyderabad) | None needed | - |
| 40 | 12-09 | Google "Silicon Engineering Intern, PhD" sent | "UVM" in chip design = Universal Verification Methodology, matched product code UVM | Fixed in #52: a product code found only in the description needs a security word within 150 characters (`_SECURITY_NEAR`). PR #51's own fix was not merged (PR closed) | 52 |
| 41 | 12-09 | PC run and GitHub run overwrote each other's saved files: sent-log lines and remembered jobs lost (reproduced) | Both saved with `git pull --rebase -X theirs`, which keeps one side | `scripts/merge_state.py` combines both sides (registered in `.gitattributes`, `scrape.yml`, `run_on_pc.bat`) | 52 |
| 42 | 12-09 | One failed Telegram message made the whole batch re-send | Nothing in a batch was marked sent unless every message went | Only the jobs not delivered are re-sent | 52 |
| 43 | 12-09 | Email sent every run, not as a fallback | `notify()` sent Telegram and email | Email only if Telegram fails; `EMAIL_MODE=always` sends both | 52 |
| 44 | 12-09 | "3-5+ years" rejected as 5+; "Years of experience: 8" kept as unspecified; "Distributed Systems Security Engineer" counted as remote | Two patterns, larger number won; "Experience: N" form not read; remote check searched the title | Fixed (tests in `tests/test_requests_2026_12_09.py`) | 52 |
| 45 | 12-09 | Excluding a company also hid companies whose name contained it ("Arm" hid "Armis") | Substring match | Whole-word match | 52 |
| 46 | 12-09 | Request spacing to one site not safe across threads | No lock on `_last_hit` | Lock added (`src/http_client.py`) | 52 |
| 47 | 12-10 | PR #52 changed matching rules without the owner's OK: "preferred" years rejected jobs, senior titles dropped, same title within 30 days held back even in a new city | Author's own judgement | Owner decided: preferred never rejects; senior titles kept and tagged; reposts held back only when every city was already sent | 52 |
| 48 | 12-10 | "Preferred Qualifications:" on a line of its own: its years read as REQUIRED, job rejected | Header split into "Preferred" + "Qualifications:" | Header kept whole; Markdown bold headers read too | 52 |
| 49 | 12-10 | Repost merging could lose a city: under the 60-job cap, through an old copy listed first, "Mumbai" taken as "Navi Mumbai", "2 other locations" | Word-based city matching; merge before the freshness rule; copies marked seen before delivery | Whole place names; unreadable locations always sent; merge after freshness; copies marked seen only with their alert | 52 |
| 50 | 12-10 | 28 jobs sent twice (12-10 11:58 IST scheduled run) | PR #52's test run on its branch sent 31 jobs but saved "already sent" only on the branch | Gone once #52 merged. Rule: don't run the workflow on a branch | 52 |
| 51 | 12-10 | Job pages opened without checking robots.txt | `src/enrich.py` (from #52) had no check | robots.txt checked before every job page | 53 |
| 52 | 12-10 | Pages forbidden by robots.txt still opened on Python 3.11 (PC) and 3.12 (GitHub) | `urllib.robotparser` follows RFC 9309 only from 3.13 (first-match, no wildcards); our tests ran on 3.13 | Own matcher `src/robots.py` (no regex, longest match, wildcards); a test runs it on every installed Python. Sitemap reader uses it too | 53 |
| 53 | 12-10 | A site's long Crawl-delay could push a GitHub run past its 40-minute limit (nothing sent) | No upper limit | Job-page reader skips a site above 10 s, sitemap above 30 s | 53 |
| 54 | 12-10 | robots.txt policy | Owner decision | Missing or unreachable robots.txt = page opened; forbidden = not opened. Avature and SuccessFactors job pages now checked too | 54 |
| 55 | 12-10 | Could happen (found with the matcher, never seen in a sent log): "Technical Support Engineer" with ZIA/ZPA/UVM in the description would be sent | Rule "support roles: never" existed only as "no support keywords" | Titles with "Technical Support", "Escalation Engineer", "Customer Success Engineer" rejected | 54 |
| 56 | 12-10 | Accenture watched | Owner: service-based company | `enabled: false` in `config/companies.yaml` | 54 |
| 57 | 12-10 | PR #52 edited `.github/workflows/scrape.yml` (not the cron lines) | Rule "AIs don't edit that file" not followed | Edit was harmless (merge-driver setup). Rule restated in CLAUDE.md / AGENTS.md | 52 |
| 58 | 12-10 | Scheduled runs start late and some slots get no run at all. Scheduled run starts (IST): 12-10 11:58; 12-11 01:47, 07:32, 11:39, 13:44 | GitHub delays scheduled runs under load and may drop them (GitHub's documented behaviour); cause for this repo not confirmed | **OPEN**. Cron moved to :45 by the owner (689d322, 12-11 21:22 IST). Options for the owner, not decided | - |
| 59 | 12-10 | No daily digest Excel for 12-10 (`state/last_digest.txt` = 2026-12-09) | Digest only from a run that reaches its send step (after the scan) at 22:00-00:59 IST; that night's run started 01:47 | **OPEN**: consequence of #58 | - |
| P1 | 12-08 | Process: "judge the 18:00/22:00 runs" advised when the schedule had never fired | Claimed without checking run history | Rule: check before stating | - |
| P2 | 12-09 | Process: Avature reader built from a page summary | Did not use the raw page | Rule: build from real saved pages | 32 |
| P3 | 12-09 | Process: told the owner the first PC run looked back 14 days (it was 1) | Described the design from memory instead of reading `pc_cutoff` | Rule: read the code and name the file before describing behaviour; independent reviewer per PR | - |
| P4 | 12-09 | Process: "0 postings" reported for 2 days without questioning it | Label not checked against what the reader counts | Audit tool; health limitation documented | 50 |
| P5 | 12-10 | Process: told the owner the schedule stopped because PR #52's commit (author "claude") changed who "owns" the schedule | Based on one afternoon of missing runs; later runs show the schedule kept firing, only late | Rule: check run history over a longer window before explaining; label theories as unconfirmed | - |
| P6 | 12-10 | Process: said PR #52's senior-title drop applied only to short descriptions (it applied always) | Read one code path, not all | Rule: read every path before describing behaviour | - |
| P7 | 12-10 | Process: rejected a broad list of support titles when the owner said "technical support" | Widened the owner's rule without asking | Narrowed to exactly what the owner chose. Rule: implement exactly what is asked; ask before widening | 54 |
| P8 | 12-10 | Process: robots.txt code passed tests on 3.13 but leaked on 3.11/3.12; told the owner a forbidden page "loses no job" (overstated) | Tests only on the workspace's Python; claim not checked against all readers | Cross-version test; independent reviewer caught both | 53, 54 |

| 60 | 12-11 | Failed PC scans could advance the shared date; Workday search errors appeared successful and later exceptions discarded earlier results | Window ignored failures; reader swallowed errors; eager list conversion lost partial results | Hold the shared date on failure (14-day maximum), retain yielded results and report Workday search failures; ordinary detail-page HTTP errors still log and continue | 56 |

| 61 | 12-11 | Workday production searches silently stopped after 200 results per term | Ten-page cap | Production reader continues to the reported total, subject to existing time/rate limits; failure retains earlier results and holds PC window | This PR |
| 62 | 12-21 | Owner: reject threat research / threat intel / malware research titles; add 83 companies from ChatGPT's India Portal Review | Owner decision | Title patterns in `DEFAULT_EXCLUDE_TITLE_PATTERNS` (`src/matcher.py`, test `tests/test_threat_research_block.py`); companies staged in `config/candidates.yaml` / `config/detect_list.txt` for PC checks (HANDOFF §6 item 10) | This PR |
| 63 | 12-21 | PC check of the 45 staged companies: 42 OK, 3 FAIL (Netflix, Takeda 422; Wabtec 403); 5 passed but looked wrong; 3 showed exactly 2000 | Wrong or regional boards found by web search; 2000 = board total from one unfiltered request | 34 moved to `companies.yaml`; Takeda/Intuit as sitemap candidates; 6 to `detect_list.txt`; the bot's Workday reader has no 2000 cap (HANDOFF §6 item 10) | This PR |
| 64 | 12-22 | Owner decisions on the staged companies | Owner decision | Applied Materials and Walmart Global Tech moved to `companies.yaml`; Vantor dropped (US security clearance roles not wanted); Abbott and Intuit stay candidates | This PR |
| 65 | 12-22 | Owner: skip jobs needing a US security clearance (they need US citizenship), at every company | Before: only non-India remote jobs were checked for clearance | `needs_us_clearance` in `src/matcher.py`, checked on title + description for every job; test `tests/test_us_clearance_block.py` | This PR |
| 66 | 12-22 | Owner: Abbott, Takeda, Intuit go live (validate OK on the PC); Takeda/Intuit samples all outside India | Sitemaps list jobs worldwide | Moved to `companies.yaml`; India jobs chosen by the job link's city, checked by `tests/test_sitemap_india.py`; candidates.yaml now empty | This PR |
| 67 | 12-22 | Owner: add 89 employers (batches A + B from ChatGPT's 399-company review) as candidates; then dropped Expeditors (logistics service company): 88 | - | Staged in `config/candidates.yaml` for `validate_on_pc.bat` (HANDOFF §6 item 11) | This PR |
