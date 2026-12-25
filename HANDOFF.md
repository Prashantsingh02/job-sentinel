# HANDOFF: read this first

Last updated: 2026-12-25, by Claude (§3 counts, §4 counts, §6 item 23 updated; the rest as checked on 2026-12-11). Every statement below was checked against the code on
`main` at commit 689d322 and against GitHub's run history at that time; file references are given so
it can be re-checked. Where something is NOT verified, it says so.

## 1. What it is

A job-alert bot. It reads the job sites of a fixed list of companies (`config/companies.yaml`),
keeps only cybersecurity jobs that fit `REQUIREMENTS.md` (0-3 years required, India or remote open to
India), and sends each NEW job once to Telegram, with an Excel file of the run. No LinkedIn, no
logins, no paid services. The owner (GitHub: Prashantsingh02) is not a programmer and approves every
change by merging pull requests.

## 2. Where everything lives

| What | Where |
|---|---|
| Code + config + bot memory (source of truth) | GitHub `Prashantsingh02/job-sentinel`, branch `main` (PUBLIC repo) |
| Copy used by the PC runs | `X:\job sentinal\repo` on the owner's Windows PC (a git clone; `git pull` updates it) |
| Old working copy | `X:\job sentinal\code`: out of date. Do not use it. |
| Old history (ledger, research, old plan) | `X:\job sentinal\shared\`, `X:\job sentinal\PLAN.md` (2026-12-08; out of date, this file supersedes it) |
| Telegram secrets for GitHub | repo Secrets `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` (optional `SMTP_*` for email) |
| Telegram secrets for the PC | `X:\job-sentinel-secrets\job-sentinel-secrets.txt` (owner moved it 2026-12-22; `X:\job-sentinel-private\` now holds his Oracle SSH keys and is still accepted as a fallback), outside the repo. NEVER paste the token into any AI chat or file. |
| Matching rules | `REQUIREMENTS.md` |
| Every issue found so far | `ISSUES_LOG.md` |
| Instructions for AIs | `CLAUDE.md` (Claude), `AGENTS.md` (ChatGPT / Codex / others). Claude and ChatGPT both write code (from 2026-12-11); whoever wrote a PR, the other checks it |
| Code-level detail | `README.md` |

## 3. How it runs

Two runners. Which one scans a company: `Company.where` in `src/models.py`: the `runner` field if
set, otherwise Workday companies -> `pc`, everything else -> `github`.

On `main` (2026-12-11; +34 added 2026-12-21, +126 on 2026-12-22, +24 on 2026-12-23, +131 on 2026-12-25, +43 on 2026-12-26): **574 companies in the file, 563 enabled: 347 on
GitHub, 216 on the PC** (213 Workday + RTX, Google, Apple, which have `runner: pc`). 11 are `enabled: false`: Zscaler
(employer), Accenture (service-based company, owner 2026-12-10), Abnormal Security, Atlassian,
Nutanix, HashiCorp, Rippling, Splunk (Cisco), Lacework (Fortinet), ServiceNow, Chargebee; reasons are
in comments next to each.

### GitHub runs (`.github/workflows/scrape.yml`)
- Four cron lines, `45 4 * * *`, `45 8 * * *`, `45 12 * * *`, `45 16 * * *` (UTC) = **10:15, 14:15, 18:15,
  22:15 IST** (owner changed them from :46 in commit 689d322, 2026-12-11 21:22 IST). The comment lines above the cron (lines 5-7) still say
  ":17"; they are stale. **Only the owner edits this file. AIs never edit it at all.**
- **Status: the schedule fires, but late, and not every slot.** Scheduled runs so far started at
  (IST): 12-10 11:58; 12-11 01:47, 07:32, 11:39, 13:44. GitHub documents that scheduled runs can be
  delayed under load and, if the load is high enough, dropped (GitHub docs, `schedule` event). Which slot each run belonged to
  can't be told from GitHub's data. See ISSUES_LOG #58 (open).
- Earlier theory "the schedule stopped because an AI's commit changed the workflow file" was WRONG
  (ISSUES_LOG P5): runs kept coming after that commit, just late.
- Consequence: the daily digest Excel is sent only by a run that REACHES THE SENDING STEP (after the
  scan) between 22:00 and 00:59 IST (`now` taken at the send step, `is_end_of_day_run`,
  `DIGEST_HOUR_IST`, `DIGEST_WINDOW_MIN` in `src/main.py`). The 12-10 late-night run started at
  01:47, so there was no digest for 12-10 (`state/last_digest.txt` = 2026-12-09). ISSUES_LOG #59.
- Manual switches ("Run workflow" button): `seed` (remember everything, send nothing), `validate`
  (test `config/candidates.yaml` from GitHub), `workday_diagnose`.
- **Never run the workflow on a branch**: its "already sent" record is saved only on that branch,
  so `main` sends the same jobs again (ISSUES_LOG #50).
- Freshness: an unseen job whose posting date is known and older than 14 days (`FRESH_DAYS`) is
  remembered silently, not sent. Unknown dates are sent.

### PC runs (`scripts/pc/*.bat`, owner double-clicks)
- `run_on_pc.bat`: `git pull`, Python venv, `python -m src.main --where pc`, then commits the
  `state/` files and pushes, verifying GitHub really has the commit.
- Time window (`pc_cutoff`, `src/main.py`): postings dated on or after the day BEFORE the last PC run
  (`state/last_pc_run.txt`), never more than 14 days back. The date moves forward only when every
  alertable job went out (`should_advance_pc_mark`) AND every company scan completed successfully.
  Any failed company holds the shared PC window open; the 14-day maximum still applies.
  Partial results yielded before a reader fails can still be sent, while health records failure.
  Workday search request errors propagate; ordinary detail-page HTTP errors are logged and scanning continues with an empty description, as before. Rate and time limits still propagate.
- First look (owner, 2026-12-25): a company not yet in `state/pc_first_look.json` is read 14 days back instead. It is
  added to that file once it was read without error and all its alertable jobs were delivered; until then every
  PC run looks 14 days back for it. The file does not exist before the first run with this change, so that run
  is the catch-up for all PC companies: at most 60 alerts a run, and a longer run.
  What it can find: 113 of the 198 companies were first scanned on 2026-12-22 or later, so their earlier jobs are new to the bot. The other 85 have been
  covered since about 2026-12-07; for them it only adds jobs an earlier run missed. Jobs older than 14 days are not sent.
  If the log says "Capping notification", run the PC again the same or next day until it no longer does: a waiting job that passes 14 days is dropped.
  A company that hits the 12-minute limit every run would never be covered and would hold the shared date (T-Mobile is the likeliest, a theory): look for "company time limit".
  Renaming a PC company gives it a new first look and new job ids, so up to 14 days of its jobs can repeat.
  Jobs already remembered in `state/seen_jobs.json` are not sent by it, including any that an earlier run
  remembered silently as too old (possible for Apple and RTX: only the Workday reader skips old jobs unread).
- Last PC run: see `state/last_pc_run.txt`.
- Workday India filter (`find_india_facet`): an option named "India" plus every India place in the same
  list (Qualys lists offices: "India" and "Pune" are separate). An old saved filter (no `ids`) on a
  "locations" list (only Qualys) is found again once on the next PC run; old country filters are kept (#38).
- Pacing: 8 companies in parallel, 3 s between requests to the same Workday site, 12 min per company,
  60 min for all Workday work on the PC (`src/adapters/workday.py`). Production searches page past 200 results up to the reported total; existing time/rate limits still apply and their failures retain partial results and hold the PC window. The standalone audit tool retains its separate ten-page limit.
- Other PC tools: `validate_on_pc.bat`, `find_companies_on_pc.bat`, `detect_systems_on_pc.bat`,
  `audit_on_pc.bat` (see `scripts/pc/README.md`).

### Saving state when two runs overlap
Both runners save `state/seen_jobs.json`, `state/sent_log.jsonl` and `tracker.xlsx`. If they overlap,
`scripts/merge_state.py` combines both sides instead of one overwriting the other (registered in
`.gitattributes`, `scrape.yml`, `run_on_pc.bat`). Before 2026-12-10 one side's records were lost
(ISSUES_LOG #41). Still better not to start a PC run while a GitHub run is going.

### What every run does (`src/main.py`)
1. Read each company (parallel; one failing company never stops the run).
2. Match (`src/matcher.py`). A job that passed with experience "unspecified" on text under 600
   characters: open its own page and judge again (`needs_detail`, `src/enrich.py`, max 10 pages per
   company, robots.txt as in REQUIREMENTS.md).
3. Drop already-seen jobs (`state/seen_jobs.json`, kept **30 days** from first seen since 2026-12-22, was 180;
   `RETENTION_DAYS` in `src/state.py`). A job still listed after that counts as new; the freshness rule (step 4)
   keeps it silent when its date is known and old. Sent again about every 30 days while still listed: jobs with
   NO date (Google; SuccessFactors table sites ZF/Volvo/Alstom; Avature sites without a date: Siemens, MetLife;
   sitemap jobs with no page date and no `<lastmod>`; any reader whose date field is empty). Jobs whose only date
   is a "last changed" date (sitemap `<lastmod>`, Greenhouse `updated_at`) are kept remembered while still
   listed (`listed:<id>` keys) and forgotten 30 days after last listed, so a page edit can't re-send them. Also: unless
   the job's real posting date is now later than the one remembered (`posted:<id>` keys in the same file):
   then it is sent again (owner, 2026-12-22). Workday: when its "Posted Today / N Days Ago" date is at least
   2 days later than the later of first seen and the date stored with it (option A; "30+ Days Ago" never counts); Greenhouse only on
   `first_published`; sitemap sites only on a job page's `datePosted`. Within 30 days of the last alert, the
   30-day repost rule still holds it back (same title + same cities).
4. Freshness rule, then repost rule (`src/dedupe.py`: same title + same cities in 30 days held back).
5. Send at most 60 new jobs per run (`report.max_jobs_per_run` in `config/settings.yaml`); the rest
   next run. Jobs are marked seen only after Telegram (or email fallback) accepted them; a partly
   failed batch re-sends only what wasn't delivered.
6. Log sent jobs to `state/sent_log.jsonl`; daily digest Excel (see §3 GitHub runs) with a
   "Company health" sheet.
7. Health (`src/health.py`): Telegram warning, once a day per company, after 3 failed runs in a row
   or 6 runs in a row with 0 postings. For Workday, "postings" now = search results the board listed,
   before the date filter (ISSUES_LOG #37, fixed): India results where the board has an India filter;
   worldwide results for the 8 boards without one (abrdn, Darktrace, LBG, Snyk, T-Mobile, Travelers,
   T. Rowe Price, Wellington; `state/workday_facets.json`).

## 4. Readers (job systems supported)

`src/adapters/__init__.py`. Counts = enabled companies on `main`.

| `ats` | Count | How it reads |
|---|---|---|
| workday | 213 | `/wday/cxs/<tenant>/<site>/jobs` JSON (tenant = first part of `workday_host`, or `workday_tenant` if set: Ribbon; Magna on `wd3.myworkdaysite.com`) + detail per shortlisted job. PC only. India filter when the board has one (cached in `state/workday_facets.json`), terms `security`, `SOC`, `vulnerability`; otherwise 7 terms worldwide, filtered by location text |
| greenhouse | 115 | public boards API |
| sitemap | 38 | careers-site sitemap.xml + job pages (robots.txt checked) |
| oracle | 21 | Oracle Recruiting Cloud REST; India location id cached in `state/oracle_facets.json` |
| ashby | 41 | public job board API (GET) |
| lever | 31 | public postings API |
| smartrecruiters | 26 | public postings API; `country: in` filter for Bosch, Western Digital, Arista, Continental, Avery Dennison, NielsenIQ, Grab, SAP, Nemetschek, Experian, Wabtec, Eurofins, Sutherland, Nexthink, Sixt, Syngenta, Dr. Reddy's, Intuitive Surgical, Smiths Group, Sopra Steria, Nielsen; Freshworks, PhonePe, Swiggy, Check Point, ixigo read without it |
| eightfold | 11 | `/api/pcsx/search` (Microsoft, Qualcomm, Ericsson, Eaton, Lam, HP, Boston Scientific, Fortive, Infineon, NAB, UKG) |
| successfactors | 31 | search-results table, job tiles (read automatically when there is no table), JSON search (`sf_json_locale`, falls back to HTML) or RSS feed (`sf_feed_locale`); `sf_location_search: false` skips the India search; job pages robots.txt-checked |
| jibe | 5 | `/api/jobs` (AMD, Schneider, PepsiCo, ICE, MSCI) |
| avature | 9 | SearchJobs pages + JobDetail pages, robots.txt-checked (Siemens, MetLife, Macquarie, Bloomberg, BMC, Tesco, EA, Lenovo, Deloitte) |
| phenom | 12 | POST `/widgets` refineSearch with the site's refNum and India country filter (`src/adapters/phenom.py`, 2026-12-22); built from Prashant's captured requests; P&G, Disney, Roche, Snowflake, Siemens Healthineers, OpenText (live 2026-12-23), Cencora, DHL, Zimmer Biomet, IDFC FIRST Bank, Thermo Fisher Scientific, Merck KGaA |
| spire2grow | 2 | GET `io.spire2grow.com/ies/v1/p/requisition/_search` with WorkspaceId + workflowId headers (`src/adapters/spire2grow.py`, 2026-12-22); built from Prashant's captured request; Myntra, Tata Communications (live 2026-12-23) |
| comeet | 2 | one page per company with all jobs embedded (`src/adapters/comeet.py`, 2026-12-25): Upwind, Coralogix |
| jobvite | 3 | search list + job pages, robots.txt-checked (`src/adapters/jobvite.py`, 2026-12-25): Varonis, Barracuda, Aryaka; reads four list layouts |
| amazon | 1 | amazon.jobs search JSON |
| google, apple | 1 + 1 | their own careers pages (`src/adapters/bigtech.py`), PC |

Adding a company = config only: add to `config/candidates.yaml` -> owner runs `validate_on_pc.bat`
(or the GitHub `validate` switch) -> if OK with titles that clearly belong to that company, move it to
`config/companies.yaml` in a PR. Dropping a company (or deciding not to add it): add a line to
`config/dropped_companies.md` (date, reason, PR) in the same PR.

## 5. Matching

Full rules with code locations: `REQUIREMENTS.md`. Changed on 2026-12-10 by owner decision:
preferred years never reject; senior titles kept and tagged; Manager / Tech Lead titles rejected;
only "Technical Support", "Escalation Engineer", "Customer Success Engineer" rejected as support;
reposts held back only when every city was already sent; robots.txt: only an existing "no" stops a
page; Accenture switched off. 2026-12-21: threat research / threat intel / malware research titles
rejected (Threat Hunter, SOC, Detection, Incident Response still pass). 2026-12-22: any job asking for a
US security clearance (TS/SCI, Top Secret, Secret, U.S./DoD/federal clearance) is skipped, India jobs too.

## 6. Open items (2026-12-11)

1. **Unreliable GitHub schedule** (ISSUES_LOG #58). Not decided. Options for the owner:
   (a) accept it and rely on the PC run daily; (b) an outside service calls GitHub to start the run
   (`repository_dispatch`); this needs a GitHub token stored with that service, which is a security
   trade-off; (c) a scheduled task on the PC (only works while the PC is on).
2. **Missed digests when the late-night run reaches its send step after 00:59 IST** (#59). Possible
   fix: widen `DIGEST_WINDOW_MIN` or send the digest from the first run of the next day. Owner to decide.
3. **Run the PC** after the first-look change is merged: that run is the 14-day catch-up (#35). Run it again the same or next day if the log says "Capping notification".
4. (Done 2026-12-25: 14-day catch-up, see §3 PC runs.)
5. Qualys: India filter fixed (#38). After the next PC run, check the log line "Qualys: Workday India filter ..." or run `audit_on_pc.bat`.
6. Other service-based companies in the list: not reviewed.
7. Parked companies, with reasons in `config/candidates.yaml` comments: Dell (blocked everywhere),
   IBM, Kyndryl, Eli Lilly, Goldman Sachs (robots.txt), BMW, BNP Paribas, Lockheed Martin, L3Harris,
   John Deere. Job system still unknown: Safran, Daimler Truck, Cummins, Otis,
   Fidelity Investments, PIMCO, Nomura, Julius Baer, Carlyle, Raymond James, D. E. Shaw,
   Morningstar, SS&C, Cognizant, ADP, eBay, Vodafone, DXC, NatWest, HSBC, UBS. Taleo and BrassRing
   have no reader. (List carried over from 2026-12-10; not re-checked.)
8. Stale comment lines 5-7 in `scrape.yml` (say ":17"). Owner-only file.
9. `scripts/pc/run_on_pc.bat` pulls `main` into whatever branch `X:\job sentinal\repo` is on and
   pushes it to `main` (lines 11, 53). Any local commit in that folder (any branch, `main`
   included) would reach `main` unreviewed, and uncommitted edits are used by the run. Rule for
   now: that folder stays on `main` with no changes; no AI works in it (AGENTS.md, CLAUDE.md).
   Possible safety fix (not built, owner to decide): make the script stop if the folder is not on
   `main`, is ahead of GitHub, or has changed files.

10. **83 companies from ChatGPT's India Portal Review (2026-12-21).** PR #60 staged them; the owner ran
    `validate_on_pc.bat` (42 OK, 3 FAIL) and `detect_systems_on_pc.bat` on 2026-12-21.
    - **Live (34, `config/companies.yaml`):** 3M, Allstate, Amgen, Baxter International, BD, Cardinal
      Health, Chevron, Coca-Cola, Corteva, Danaher, Dover, Dow, DuPont, Ecolab, General Mills, Global
      Payments, Hartford, J&J, KLA, LKQ, MUFG, Marvell, Medline, Medtronic, Rockwell Automation, Stryker,
      TJX, Thomson Reuters, TransUnion, Viatris, Warner Bros. Discovery (Workday, PC), Samsara, Veeva,
      Avery Dennison (GitHub). The validate output itself was not seen by Claude, only a summary.
      31 more Workday companies on the PC: the PC run takes longer; the 60-minute Workday limit
      (`WORKDAY_BUDGET_S`, `src/adapters/workday.py`) could now be reached (theory, not measured).
    - **Still in `config/candidates.yaml`:**
      - Nothing left. Moved live on 2026-12-22 (owner): Applied Materials, Walmart Global Tech, Abbott
        (all three listed exactly 2000 in validate: the board's unfiltered total from ONE request, `probe`
        in `scripts/validate_companies.py`; the bot's reader has no 2000 cap, it pages each India-filtered
        search term to its total, `fetch` in `src/adapters/workday.py`; whether Workday itself stops at
        2000 is not checked). Abbott's India evidence was thin (one cloud role in Mumbai, per the owner's chat).
      - Takeda and Intuit (Radancy sitemaps, validate OK 2026-12-22: 944 / 599 jobs worldwide, all sample
        titles abroad) moved live. India jobs are picked by the city in each job link
        (`/job/bengaluru/...`): non-India cities are never opened and are dropped by the location rule
        (`tests/test_sitemap_india.py`). How many India jobs each site lists is not checked.
      - Vantor: dropped by the owner 2026-12-22 (jobs need US security clearance: not wanted).
    - **Netflix, Wabtec, FedEx, Walt Disney, Boston Scientific, P&G** (failed or suspicious on 2026-12-21): see
      the 2026-12-22 retest notes below.
    - **Delta Air Lines:** detector saw Avature but no address ("name only"). Its label "needs Avature
      reader" is an old fixed text in `scripts/detect_systems.py` (`SYSTEMS`), written before the reader
      existed: the bot does read Avature (Siemens, MetLife, Macquarie). An Avature `SearchJobs` address
      for Delta was not found; open.
    - **Open:** United Airlines (Phenom: see item 15), DTCC (detector rate-limited, 429), Fastenal (system unknown).
    - Boeing and General Motors: left out (rejected earlier by Claude, Finder Batch 3, for too few India
      jobs); owner to decide.
    - No portal found for 31 at the time (SAP, McDonald's and Vertiv were added later): BAE Systems, Citizens Financial Group, Colgate-Palmolive, Equinix, Experian,
      ExxonMobil, HCA Healthcare, Ingersoll Rand, Intuitive Surgical, Kenvue, Lear, Lumen Technologies,
      Meta Platforms, Nike, Paccar, Pearson, Principal Financial (earlier detector found
      iCIMS: no reader), Resideo, SAP (added as a SuccessFactors candidate 2026-12-22), SMBC, Southwest Airlines, Tesla, Textron, UPS (Supply Chain
      Solutions), Voya Financial, Whirlpool, Zimmer Biomet, Zoetis, Zurich Insurance.
11. **88 more employers (2026-12-22)** from ChatGPT's review of the 399-company document (owner: "Add both
    batches"; Expeditors dropped). Validate on the PC (2026-12-22, summary from the owner's chat): 80 OK ->
    live in `config/companies.yaml` (36 Workday on the PC; 24 Greenhouse, 8 Ashby, 9 Lever, 3
    SmartRecruiters on GitHub). Board ids come from job links, not saved responses.
    - **Autodesk (live, flagged):** only 3 postings on `autodesk.wd1/Ext`, though web search shows its India
      jobs (Pune, Bengaluru) on that same site. Check the next PC run's log for Autodesk.
    - **Retest 2026-12-22 (after PR #65):** Canonical (`canonical`, 319) and NXP (`nxp.myworkdayjobs.com/careers`,
      828) OK -> live. Still in `config/candidates.yaml`:
      - Ribbon: new optional `workday_tenant: vhr_genband` (the owner's chat found the tenant has an
        underscore; host stays `vhr-genband.wd1`). Code: `_endpoint` in `src/adapters/workday.py`, `probe` in
        `scripts/validate_companies.py`; test `tests/test_workday_tenant.py`. `scripts/workday_diagnose.py`
        still uses the host's first part (not changed).
      - Boston Scientific: the SAME Eightfold board as on 2026-12-21 (`bostonscientific.eightfold.ai`), which
        then showed only 2 postings; the detector confirmed Eightfold. Retest; if still 2, another address is
        needed (its jobs also appear on jobs.bostonscientific.com).
      - Netflix (Eightfold `explore.jobs.netflix.net`, domain `netflix.com`): new candidate.
      - Sandisk: moved to Avature (avature.sandisk.com, owner's chat); the exact SearchJobs address is needed.
      - Confluent: bought by IBM, jobs on IBM's Avature board. Not added: the Avature reader has no company
        filter of its own, but it keeps a filter already written in the `avature_url` address (`_search_url`,
        `src/adapters/avature.py`), so an IBM search address filtered to Confluent could work. Not testable
        from here: careers.ibm.com gave the bot an empty page (parked 2026-12-09). Needs a saved IBM search page
        (with a Confluent filter) from the owner's PC.
      - Lookout, Highspot: right boards, no open roles. McAfee: careers.mcafee.com timed out (detect list).
    - **Wabtec, FedEx:** own careers sites with a sitemap (owner's chat: about 630 jobs / 44 India; 50 India,
      mostly customer care and supply chain; owner keeps FedEx). The exact sitemap address and a sample job
      link are needed to build the entries; not guessed. On `config/detect_list.txt`.
    - **Phenom (Disney, P&G, United):** a Phenom reader was built later (item 15); Disney and P&G are
      candidates there, United is on the detect list.
    - **PC load:** 156 companies on the PC (was 85 on 2026-12-11). The 60-minute Workday limit
      (`WORKDAY_BUDGET_S`) is more likely to be reached; jobs not reached wait for the next run (theory, not
      measured). Watch the next PC run's time.
    - Rakuten: only the Rakuten Symphony Workday site. ixigo is read without the India filter.
12. **Rest of the 399-company list (308, 2026-12-22, owner: "Rest of the 399 list")**, sorted by job system:
    - **55 candidates** in `config/candidates.yaml` (systems the bot reads): 37 SuccessFactors-style (`sf_url` =
      site root; validate will show if a site needs feed mode or isn't SuccessFactors), 7 Greenhouse, 6 Lever,
      3 SmartRecruiters, Fortive (Eightfold), Bloomberg (Avature). Addresses from the research doc, not verified.
    - **101 on `config/detect_list.txt`** (own sites, Radancy-style, unknown): run `detect_systems_on_pc.bat`.
      Flagged there for the owner (possible rule breaks, kept): Netenrich (MSSP), Strobes Security (pentest
      services), Amdocs (large IT-services arm), Mahindra Group (includes Tech Mahindra), HARMAN (IT-services
      division). Addresses to check: PhysicsWallah (may be a learner job portal), TotalEnergies ("careers-duplicated").
      Keysight moved here from iCIMS: its address looks SuccessFactors-style.
    - **46 need a reader the bot doesn't have:** iCIMS 8, Phenom 8 (+ Disney, P&G, United, Eli Lilly already waiting = 12; + GSK, Maruti Suzuki found by the detect run, item 13 = 14; reader built, item 15),
      Jobvite 8, Workable 4, Trakstar 3, Keka 2, Kula 2, gr8 People 2, and 1 each: Taleo, Recruitee,
      Recruiterflow, PeopleStrong, SenseHQ, Rippling, Dayforce, Cornerstone, Talent-Soft.
    - **18 only on job boards** (Naukri, Wellfound, YC, investor boards, Talent500): no portal to read. Sequretek
      among them is an MSSP (possible rule break).
    - **86 with no careers address** in the doc: need a portal found first:
      Arctera, DigiCert, Infoblox, Juniper Networks (HPE), Riverbed, Sectigo, HighRadius, N-able, Amagi,
      Booking Holdings, LeadSquared, LinkedIn, Netcore Cloud, Perfios, ThoughtSpot, Workiva, Automattic, LG
      Soft India, UKG, onsemi, STMicroelectronics, Apollo Global Management, Chubb, Mizuho Global Services
      India, AU Small Finance Bank, Aviva India, AXA XL, Hudson River Trading, IndusInd Bank, Jefferies,
      Manulife (John Hancock), Millennium, SBI Card, Sun Life Global Solutions, Tower Research Capital, AIG,
      HDFC Life, Natixis, Squarepoint Capital, Dream Sports (Dream11), Adani Group, Axis Bank, Bharti Airtel,
      Delhivery, Godrej, HDFC Bank, ICICI Bank, Jio Platforms, Kotak Mahindra Bank, KreditBee, Locus, Navi,
      Nykaa, Ola (incl. Krutrim), PB Fintech (Policybazaar), Pratilipi, Rocketlane, ShareChat, TVS Motor,
      BharatPe, BigBasket, Cultfit, Decentro, Eternal (Zomato, Blinkit), INDmoney, OLX India, Tata 1mg,
      Unacademy, Urban Company, Linde Global Support Services, Ola Electric, RNTBCI (Renault Nissan), Toyota
      Connected India, Visteon, Volkswagen Group Technology Solutions India, Ather Energy, Merck KGaA, AB
      InBev GCC India, American Airlines, Costco IT India, Diageo, lululemon India Tech Hub, Nestle, Charter
      Communications, Kraft Heinz, Kroger
    - **2 held** by ChatGPT's earlier review: Epifi (Fi Money), Gartner (added 2026-12-25, item 27).
    - Possible overlaps: Juniper Networks -> HPE (live); GitHub and LinkedIn -> Microsoft (live); Booking
      Holdings -> Agoda (live); CyberArk -> being bought by Palo Alto Networks (live); Informatica -> Salesforce
      (live); HARMAN -> Samsung (live, own site); Myntra is Flipkart's (neither live); Siemens Healthineers has its
      own site, separate from Siemens (live).
13. **Validate of the 63 candidates (2026-12-22): 25 OK -> live** (Ribbon, Boston Scientific, Nium, Pocket FM,
    Cyware, Grafana Labs, ShipBob, DevRev, Fortive, Bloomberg, ANZ, Asian Paints, Bajaj Auto, Colt, Hero
    MotoCorp, Munich Re, Novo Nordisk, OPmobility, SKF, Sun Pharma, Swiss Re, Tata Consumer Products, Tata
    Motors, Vodafone Idea, adidas). Worldwide boards (e.g. Grafana: Germany/Spain; adidas: Hanoi) are fine:
    every job goes through the location rule (`location_ok`, in `Matcher.evaluate`) before any alert. Caveat:
    SuccessFactors table mode labels a row with NO location text as "India" (`successfactors.py`), so for
    those rows it relies on the site's own India search (adidas showed a Hanoi sample: check its alerts). ShipBob,
    Pocket FM, Tata Consumer, adidas had non-tech samples: kept (only security titles are sent; costs scan time).
    **38 still candidates, each with a note in `config/candidates.yaml`:** Drata moved to Ashby (fixed, retest).
    Needs a saved page or response from the PC: Lever 404 (Balbix, Clari, Observe.AI, Upstox: their
    jobs.lever.co boards show jobs), SmartRecruiters 0 (CyberArk, Verisk, Tesco Bengaluru: India jobs visible on
    their pages), Netflix (Eightfold 403), 15 SuccessFactors sites with an unrecognised layout (Air India, BT,
    Bentley, Danfoss, Fitch, Magna, New York Life, OpenText, Schaeffler, Seagate, Siemens Healthineers, Singtel,
    Tata AutoComp, Tata Communications, Worldline). Needs an address: Redis, Myntra (Greenhouse 404). On the
    detect list: Dynatrace, EA, Lenovo, Tata Digital (404/410). Retest: CommScope, Lupin, Tata Electronics (0),
    Lookout, Highspot, Confluent, McAfee, Sandisk (as before).
    **Detect run of 106 (2026-12-22): 18 more candidates**: Workday Amadeus, Assurant, Empower, NetScout, PTC,
    Unilever, Western Union, bp; Eightfold Infineon, NAB, NetApp (domains guessed); Avature BMC, Synopsys,
    L'Oreal; Oracle DP World; SuccessFactors Axis Max Life, Hyundai Motor India; Greenhouse Jamf. Candidates now 56.
    Not added: Skyhigh Security (detector found Trellix's Workday board: Trellix is live; check if Skyhigh posts
    there); Amdocs ("vs-errors", a false hit), Arm and GitHub (iCIMS hits look false); Wayfair (Avature not
    confirmed: its job links are wayfair.com/careers/job/...); Precisely (Greenhouse embed, board not found);
    Radisys (SuccessFactors, address needed); Radancy sites Cargill, Halliburton, IKEA, Veeam (need one job link
    each to build the sitemap entry); Phenom (reader since item 15): GSK, Maruti Suzuki (plus Disney, P&G again); Wabtec and Dr. Reddy's
    ("smartrecruiters my": a generic link, looks false); 71 unknown (incl. FedEx, McAfee, Keysight). 18 + 13 + 2 +
    2 + 71 = 106. The list now has 110: Dynatrace, EA, Lenovo, Tata Digital were added after that run.
14. **Validate of 56 candidates (2026-12-22, before SAP was added): 14 OK -> live**: Drata (Ashby), Amadeus,
    Assurant, Empower, NetScout, PTC, Unilever, Western Union, bp (Workday, PC), Infineon, NAB (Eightfold), BMC
    (Avature), DP World (Oracle), Jamf (Greenhouse). New failures, noted in `config/candidates.yaml`: NetApp
    (Eightfold 403), L'Oreal (Avature layout), Synopsys (Avature 0), Axis Max Life and Hyundai Motor India
    (SuccessFactors layout): all need saved pages from the PC. Earlier problems unchanged (item 13).
    **PC time limit: unknown, not measured.** No PC run has been timed since 2026-12-20, and about 80 Workday
    sites were added since then (85 PC companies on 12-11, 165 now). All Workday requests share a 0.5 s gap
    (`GLOBAL_GAP_S`, at most ~120 a minute) inside one 60-minute limit (`WORKDAY_BUDGET_S`, `configure_for_pc`),
    plus 3 s per site and 12 minutes per company. Detail pages are opened for promising titles posted since the day
    before the last completed PC run (or with an unreadable date). If the limit runs out: companies are started in
    file order, so the newest ones (at the end of `config/companies.yaml`) are the ones skipped; jobs already read
    are still sent; the failure holds the PC window (`not failures` check in `main()`), so the next run looks
    further back (max 14 days), which means more detail pages and may hit the limit again (theory). **Check the
    next PC run's duration and any "time limit" lines in its log.**
15. **Phenom reader (2026-12-22, owner's choice).** `src/adapters/phenom.py`: POST `https://<host>/widgets`
    (ddoKey refineSearch, India country filter, 50 per page, paging with `from`), link
    `https://<host><path>/job/<id>/<Title-Slug>`. Settings per company in one `phenom:` block (host, path,
    refnum, lang, country, india, id_field). **Built from the requests and replies Prashant captured in Chrome,
    described in chat, not from a saved raw reply** (CLAUDE.md asks for saved responses): the validate run is the
    first real test; saving one raw /widgets reply would let a test use real data. No job descriptions in the
    reply, so matching is on titles (short-text jobs get their page opened by `enrich`, robots.txt-checked).
    Candidates: P&G, Walt Disney, Roche, Snowflake, Siemens Healthineers, OpenText (the last two replace their
    SuccessFactors entries). Roche: a job led from another country with an Indian city among its locations is
    KEPT (owner confirmed 2026-12-22). A job with no location text is
    taken as India (the search asked for India only). Before moving any live: save one raw /widgets reply and
    open one generated link per site. Runs on GitHub by default; if GitHub gets blocked, set `runner: pc`.
    On the detect list (now shows each site's refNum): U.S. Bank, PNC, IDFC FIRST Bank, DHL IT Services,
    athenahealth, Cencora, GSK, Maruti Suzuki, United Airlines, Eli Lilly.
16. **Re-points from the owner's Chrome checks (2026-12-22), all candidates, not live-checked:** Clari ->
    Greenhouse `salesloft` (merged); Observe.AI -> Greenhouse `observeai`; Redis -> Ashby `redis`; Verisk -> Oracle
    `fa-ewmy-saasfaprod1.fa.ocs.oraclecloud.com` CX_1; Tesco -> Avature careers.tesco.com with India filter
    12328=[587056]; Bentley -> Workday `bentleysystems.wd5/bentley`; Magna -> Workday on `wd3.myworkdaysite.com`
    (tenant `magna`, site `Magna`; `workday_diagnose.py` now uses `workday_tenant` too); EA, Lenovo -> Avature
    `/en_US/careers/SearchJobs/`; NetApp, Synopsys -> TalentBrew sitemaps (NetApp's address and link pattern
    are conventions, not seen); Myntra, Tata Communications -> new Spire2Grow reader (built from the captured
    request, not a saved reply). **Dropped (owner):** Fitch, Seagate, New York Life, Singtel, Hyundai Motor India,
    Tata Digital, CyberArk (now Palo Alto, live), Upstox. Balbix: the owner asked to re-point it to Lever `safe`,
    but that board is SAFE Security, already live, so Balbix was dropped (owner agreed 2026-12-22). Owner's answers (2026-12-22): Netflix left out (its site
    refuses the bot; dropped from candidates); Sandisk tried as a normal Avature search with the India filter
    (`avature.sandisk.com/Careers/SearchJobs/?8138=48540`, a guess: its RSS feed showed only 20 of 116); L'Oreal
    on its sitemap (`careers.loreal.com/sitemap.xml`, links `/en/job/<city>/<title>/3456/<id>`, from his Chrome).
17. **Validate of 37 candidates (2026-12-23): 20 OK -> 19 live** (Clari/Salesloft, Observe.AI, Redis, Myntra,
    Verisk, Tesco Bengaluru, Bentley, EA, Lenovo, Magna, Tata Communications, NetApp, Synopsys, P&G, Disney, Roche,
    Snowflake, Siemens Healthineers, OpenText); L'Oreal stays a candidate: its sitemap titles were percent-encoded
    and title-cased before decoding ("%E7%Be%8E..."); that this is why nothing matched is a theory until the retest. Fixed in `slug_to_text`
    (`src/adapters/sitemap.py`, decodes first; plain ASCII slugs such as NetApp's and Synopsys's are unchanged).
    **Magna** (validate saw 1407 postings worldwide on `wd3.myworkdaysite.com`): the scan looks for the board's
    India filter on its first PC run (`_india_filter`, cached in `state/workday_facets.json`; 142 of 154 cached
    boards have one). With it: 3 search terms on India results only. Without it: 7 terms worldwide, every job
    then judged by its location text before any alert. Estimate, not measured: about 5-10 requests (15-30 s at 3 s per
    site) with the India filter, 10-20 (30-60 s) without, alongside other sites; see item 14 on the PC time limit. **17 problems left as candidates, nothing built:** zero:
    Confluent, Lookout, McAfee, Highspot, CommScope, Lupin, Tata Electronics; Sandisk (Avature layout); Dynatrace
    (404); "SuccessFactors layout not recognised": SAP, BT, Danfoss, Worldline, Air India, Schaeffler, Tata
    AutoComp, Axis Max Life. That error only means the first search page had none of the classic table markers
    (`successfactors.py`), so it can't tell whether SAP uses the same newer layout as BT/Danfoss/Worldline: a
    saved search page from each is needed.
18. **Newer SuccessFactors layouts (2026-12-23, owner: "Build the reader")**, in `src/adapters/successfactors.py`,
    built from the owner's Chrome-check notes (described, not saved pages), all still candidates:
    - JSON search: POST `<site>/services/recruiting/v1/jobs` (location India, 10 per page), when `sf_json_locale`
      is set. Searches each term (security, cyber, SOC, vulnerability) as `keywords`, like the HTML search; the
      owner's notes had `"keywords": ""` (all India jobs, which for SAP would hit the 200-job cap); owner chose to
      keep the security words (2026-12-23). Whether the server filters by keywords is not checked. Then if the site refuses it before any job, the HTML search is used. SAP (en_US, a guess), BT and
      Danfoss (en_GB), Worldline (en_US). Links `<site>/<brandUrl>/job/<title>/<id>-<locale>`; dates dd/MM/yyyy
      or M/d/yy.
    - Job tiles: read when a page has no table (Air India, Schaeffler, Tata AutoComp); desktop/mobile copies
      counted once; city from `job-<id>-desktop-section-city-value`. Tata AutoComp: `sf_location_search: false`.
    - Table rows with other attributes before `class="data-row"` are now read (Axis Max Life).
    Live SuccessFactors sites: no JSON unless `sf_json_locale` is set; table parsing gives the same result on the
    saved fixtures; job tiles are only tried when a page has no table rows.

19. **Validate after item 18 (2026-12-23; owner: "Go ahead with all three"):**
    - L'Oreal (sitemap, after the title-decoding fix): OK, 1431 postings worldwide -> live (385 enabled).
    - Dropped entirely (owner): Air India, Schaeffler, Tata AutoComp, Axis Max Life ("layout not recognised"
      even with the tile and row changes). Axis Max Life also taken off `config/detect_list.txt`.
    - Kept as candidates, no more guessing: SAP ("layout not recognised"); BT, Danfoss, Worldline ("JSON reply
      has no jobSearchResult", then the HTML fallback failed too). The JSON request shape came from the owner's
      notes, not a saved reply. Real replies from his Chrome are being saved (`sf-json-*.txt`, in the owner's
      saved-pages folder); fix the JSON path against those, not a summary.
    - The JSON error now names the reply's top-level keys (or its type if it isn't an object). When the HTML
      fallback also fails, the message is "JSON search: ... | then HTML search: ...", JSON first, because
      validate prints only the first 160 characters (`scripts/validate_companies.py`). Before this the JSON
      reason only went to an INFO log line, which validate doesn't show. Tests in
      `tests/test_successfactors_new_layouts.py` check the keys are within those 160 characters.
    - 13 candidates left: Confluent, Lookout, McAfee, Highspot, Sandisk, BT Group, CommScope, Danfoss,
      Dynatrace, Lupin, Tata Electronics, Worldline, SAP.

20. **SuccessFactors JSON fixed against real replies (2026-12-23)**, saved from the owner's Chrome
    (`tests/fixtures/sf_json_{bt,danfoss,worldline}.json`, tests `tests/test_successfactors_json_saved.py`):
    - A reply with no `jobSearchResult` (`{"totalJobs": 0}`) now means 0 jobs, not an error. The site sends it
      when nothing matches and also when the locale is wrong, so a site that shows 0 for every word needs its
      locale checked (BT en_GB, Danfoss en_GB, Worldline en_US, per the owner's Chrome check). Only
      `totalJobs` 0 counts as no jobs: any other reply without the list (or with an `error` key in a 200 reply)
      is still an error naming its keys, and the HTML search is then tried. HTTP 4xx/5xx are errors in
      `src/http_client.py` before the reader sees them.
    - Every place with the 3-letter code "IND" ("Oragadam, IND", "Gujarat, IND") gets "(India)" added in the
      JSON reader (owner: "IND is fine", 2026-12-23). The matcher's India rule is unchanged. The HTML, tile and
      feed paths still only know the 2-letter "IN".
    - Already right, now tested on the real replies: locale and India in the body, links (Danfoss has no brand
      segment and its `urlTitle` is used as the owner said, a literal "&amp;" included: whether that link opens
      is not checked), dates (BT/Danfoss dd/MM/yyyy, Worldline M/d/yy), every place kept. URL and 0-based
      paging were already tested in `tests/test_successfactors_new_layouts.py`.
    - Owner's counts for "security" + India: BT 13, Danfoss 2 (20 with no keyword), Worldline 6. Still
      candidates until validate.
    - **SAP**: jobs.sap.com is no longer SuccessFactors (Next.js site fed by SmartRecruiters). Now a
      SmartRecruiters candidate, company `SAPITBusinessSysteme`, `country: in` (owner's Chrome: 82 India
      postings, 34 for "security"). Not checked: whether that id covers all of SAP or one SAP entity; validate
      will show. careers.sap.com (old SuccessFactors table, 24 India rows, no dates) still has some roles; not
      added: owner to decide.

21. **Validate after PR #74 (2026-12-23): BT 13, Danfoss 2, Worldline 6, SAP 82 postings -> live** (389
    enabled). SAP is SmartRecruiters `SAPITBusinessSysteme` (82 = the India count the owner's Chrome saw); whether
    that id covers all of SAP is still not checked. careers.sap.com left out for now (owner). Still candidates (zero
    or failing): Confluent, Lookout, McAfee, Highspot, Sandisk, CommScope, Dynatrace, Lupin, Tata Electronics.

22. **Nine candidates dropped (2026-12-23, owner: "drop the nine")**: Confluent, Lookout, McAfee, Highspot,
    Sandisk, CommScope, Dynatrace, Lupin, Tata Electronics. Reason not given by the owner; all nine were zero or
    failing in the 2026-12-22 and 2026-12-23 validate runs.
    `config/candidates.yaml` was then empty (`companies: []`); McAfee and Dynatrace are also off the detect list.
    **Every dropped company is now listed in `config/dropped_companies.md`** with the date, the reason and the
    PR (owner: "keep a track of all the companies that we have dropped so far"). **Each future drop gets a
    line there in the same PR.** It is built from the full git history (fetch with `--unshallow` first: a shallow clone misses
    the early drops), this file and `ISSUES_LOG.md`; reasons the owner didn't give are marked "not recorded".

23. **Five strong fits live (2026-12-25, owner: "let's work on the five strong fits"): 394 enabled.** Claude's cloud
    environment was allowed to open boards-api.greenhouse.io, www.comeet.com, jobs.jobvite.com and www.exaforce.com (owner
    approved), so the readers were built from the real pages and run live that day: DigitalOcean 122 postings,
    Varonis 30, Upwind 93, Coralogix 56, Exaforce 7. Two of them pass the rules that day: Varonis "Cloud Security
    Architect" (India) and Coralogix "SRC Security Consultant" (Gurugram), both min 3 years.
    - New readers: `src/adapters/comeet.py`, `src/adapters/jobvite.py`. Exaforce uses the sitemap reader.
    - **NOT checked:** whether these sites answer GitHub's servers (first GitHub run will show; else `runner: pc`);
      Glassdoor >= 4.1 (owner).
    - Varonis has no dates (re-sent about every 30 days while listed). Comeet dates are "last changed" dates.
    - Sitemap reader (24 companies): a job page's country code `IN` (`addressCountry`) is now read as India; Exaforce
      writes only that, so its India jobs were rejected on location (found in review).
    - **"MDR Analyst" titles accepted for every company (owner, 2026-12-25: "Accept MDR titles")**: new title-only list
      `title_keywords` in `config/settings.yaml`, and the shared page-opening filter (`_PLAUSIBLE`, `workday.py`).
      Limits: 293 companies (Workday, SuccessFactors, Oracle, Eightfold, Avature, Jibe, Amazon, Google, Apple) are searched
      by words like "security" and "SOC", so there an MDR Analyst job is seen only if the site returns it for those;
      a medical "EU MDR Analyst" would match; "Analyst, MDR" and "MDR/XDR Analyst" don't.
      Read as "MDR Analyst", as asked; bare "MDR" also means Medical Device Regulation. Coralogix "Automation Engineer"
      (SOC automation) still matches only with a product code in the text.

24. **169-company check documented (2026-12-25, owner): `config/dropped_companies.md` section 4** lists all 140 companies that
    were missing, with the job list read and the reason. Claude's cloud environment may now also open api.ashbyhq.com,
    api.lever.co and api.smartrecruiters.com (owner approved), so 90 of the 140 (the five added included) were checked against their own job lists.
    - **36 more read later the same day (owner: "Let's work on the ones that we could not check properly"): 126 of 140.**
      None has a job that fits or an India job, so none was added. 14 are left (section 4.6 and Cathedral): blocked, gave an
      error, no list found, or not opened. The owner allowed 36 more careers sites in Claude's cloud environment for this. That does not change the bot.
    - **Added (owner, 2026-12-25: "Add all three"): Nemetschek (Bluebeam)** (SmartRecruiters `NemetschekSE2`, `country: in`),
      **Supabase** (Ashby `supabase`), **Fly.io** (Lever `fly`): 397 enabled. Five of their jobs passed the rules that day,
      all posted more than 14 days earlier, so they are remembered silently, not alerted.
      Fly.io: Lever lists its one job's country as US, so hiring in India is not confirmed. Glassdoor not checked (owner).
    - **Ten more added (owner, 2026-12-25: add the companies with any India job, even with no security role open today):**
      Wispr Flow, ElevenLabs, fal, CodeRabbit, Apollo.io, ClickHouse, Exa, Temporal (Ashby), Nebius, NinjaOne (Greenhouse):
      407 enabled. None of their jobs passed the rules that day. Glassdoor not checked. Not yet run on GitHub.
    - Doppel: looked at, not a fit today (security jobs only in the US or Canada, no India job).
    - Suggested by Claude: check the list again in mid-January 2027.

25. **New batch looked for by Claude (2026-12-25, owner: "Look for new ones"): `config/dropped_companies.md` sections 5 and 6.**
    The owner's rule for it: hires in India and has at least one security role there, at any level, even a manager (hiring may be frozen now).
    - **25 added** (432 enabled): JFrog, Endor Labs, Dragos, Anaplan, AQR, Point72, Rockstar Games, Roblox, Take-Two, AppViewX, Payoneer,
      DigiCert, HighRadius, Tower Research Capital, PubMatic, Deliveroo, Komodo Health, Sigmoid (Greenhouse), HighLevel (Lever), Airwallex (Ashby),
      Experian, Wabtec, Eurofins (SmartRecruiters), Barracuda, Aryaka (Jobvite). Glassdoor not checked (owner).
    - Jobvite reader: three more list layouts, from the real pages (`tests/test_comeet_jobvite.py`).
    - 74 more hire in India but showed no security role that day (section 6.2): look again after the hiring freeze.
    - SmartRecruiters reader: country code `in` now counts as India whatever the city (owner: "Fix the city gap"; test in `tests/test_sr_country.py`).
      Before, 299 India jobs that day were in cities missing from the reader's short list (Coimbatore, Lucknow, a typo like "Indi"), most of them
      at Bosch, Swiggy, Eurofins and PhonePe: 288 were never opened, and 1 (Wabtec) was opened and then rejected.
    - **First GitHub run with these (2026-12-25, 11:49 UTC): all 43 companies added on GitHub that day were read, 24 min 42 s** (limit 40), up from about
      16 minutes: SmartRecruiters now takes an estimated 1,800 page reads a run, 0.8 s apart. Five alerts, all from companies added that day.
    - **Open problem, not worked on:** AMD, PepsiCo, ICE, MSCI and Schneider Electric (all Jibe) have failed 31 GitHub runs in a row, last read
      2026-12-17 21:08 IST (`state/health.json`): their sites time out for GitHub. Blocking is a theory. JPMorgan Chase (Oracle) failed 5 in a row: "Response was not JSON".
    - Section 5 now lists the 288 companies from the earlier lists that still wait for something.
    - **PC finder, first run (155 names, 34 found; section 6.3):** 11 showed a security role in India and were added (443 enabled, owner:
      "Add the 11"): Genesys, Duck Creek, Blue Yonder, o9 Solutions, TD SYNNEX, SiFive, Lattice Semiconductor, ICON plc, Syneos Health, Revvity,
      Veradigm. Glassdoor not checked (owner). Not yet scanned on the PC; 18 could not be
      judged, because for Workday the finder counted every job that mentions "security" and showed three titles. Fixed: it now counts and lists
      security titles, and says when a search failed or was cut short (`tests/test_find_companies.py`).
    - **Second finder run (those 18):** Clarivate and Smith+Nephew added (445 enabled, owner: "Add both"); JLL unclear, GlobalFoundries showed no cyber role (chip jobs, one workplace safety job),
      14 with no security title that day (section 6.3). `config/find_list.txt` has the next batch (item 26).
    - Service companies: only Indian ones are out (owner, 2026-12-25). Sigmoid (data consulting, US-based, most jobs in India) added on his word.
    - Why SAP was missed until the owner named it: it was in the "no portal found" group of item 10 and nobody searched that group again.
      Of the 30 that stayed there, Experian was found this time.

26. **Big batch (2026-12-25, owner: "let's work on the companies that are already waiting", "Add a lot more companies"): `config/dropped_companies.md` section 6.4.**
    - **49 added** (494 enabled), each with an India security role seen that day; the table there names the role. Glassdoor not checked (owner).
      Not yet run on GitHub.
    - SuccessFactors reader: job links that start with a brand (`/Nomura/job/...`) and HSBC's tiles were skipped. No live company was affected.
    - Sitemap reader: `country: in` marks an India-only site whose jobs name no place; a "date posted" that is not a real date is ignored; the "skills" part of a
      job page is read too (it can hold the years asked for); `job_data_url` reads a job's data file where the page is empty without JavaScript (Pearson, Cummins).
    - AMD, PepsiCo, ICE, MSCI, Schneider Electric: owner, 2026-12-25: leave them as they are; the portal seems to be down (AMD's site does not open in his browser either).
    - **PC scan of 2026-12-25 (13:18 UTC): all 180 PC companies read, no failures, the 13 new ones included; 8 alerts.** Two of the 8 were chip-design jobs (Lattice "Design
      Verification Eng 2(IP/SoC)", SiFive "Staff Verification Engineer - Security Blocks"): the only keyword both matched was "UVM", also a
      chip-testing method. Fixed (owner: expand it to the full words): the keyword is now "unified vulnerability management", next to the phrase "vulnerability management".
    - Capco stays out (owner, 2026-12-25).
    - Phenom reader: up to 3,000 jobs a company (was 1,000; IDFC FIRST Bank lists 1,380). A broken job data file no longer loses the whole company.
    - Run time: about 28-30 minutes a GitHub run expected (limit 40): about 2,000 SmartRecruiters page reads. A further batch of big SmartRecruiters boards needs care.
    - **Two gaps in the experience check fixed (owner: "Fix both gaps"; `tests/test_missed_years_2026_12_25.py`):** (1) Greenhouse texts kept their HTML tags, so years were
      missed. Clean text also shows headings on their own line, so: a heading the bot does not know now ends "About us" / "Benefits" (else SentinelOne's
      requirements were skipped), a note in brackets counts ("Skills (Preferred)"), and "Education & Experience" is known. (2) An overall or total figure counts, not only the
      relevant part. Compared on 18,207 live Greenhouse, Lever, Ashby, Jobvite and Comeet jobs, judged as if all were in India: 20 security jobs now rejected (all really ask
      for 5+), 2 newly passing (Anthropic, 8+ only preferred). Plus FedEx (6 overall).
    - **Third cause fixed (owner: "Fix the third too"):** words like "company", "history" or "customers" made the check take a sentence as being about the employer and ignore its
      years (Airwallex 5+, Okta 8+). In a requirements list, or a line that starts with the years, only words that name the employer ("we", "our", "in business" ...) do that now. A line
      may also have a short label first ("Engineering depth: 6+ years in ...", Komodo Health). Same 18,207 live jobs: 13 more security jobs rejected, all asking for 5+; none newly passing.
    - 246 still wait. Do not rerun the detector on `config/detect_list.txt`: it ran on 2026-12-22. Web search for a real job link is what worked.

27. **The PC finder's big run (2026-12-25; 550 names, 80 found): `config/dropped_companies.md` section 6.5.**
    - **18 added** (512 enabled), all Workday, on the PC: IQVIA, Zoetis, Edwards Lifesciences, Solventum, Unisys, Rackspace, RIB Software, Zelis, Guidehouse, Gartner, Sandoz, Blackbaud, Crowe, Diligent, ResMed, Diageo, Ciena, Apollo Global Management. Judged by job title; Glassdoor not checked (owner). Not yet scanned.
    - 58 more hire in India but showed no security title that day; 470 not found on Workday.
    - Next ideas: web search for real job links of the 246 waiting companies (that is what worked for HSBC, FedEx ...), and another look at the "no security role" lists after the hiring freeze.
    - **8 more found by web search the same day (520 enabled; section 6.6):** Dassault Systemes, Kroll, Societe Generale, TTEC (sitemap), McDonald's, Fujitsu (SuccessFactors), Vertiv
      (Oracle), Thermo Fisher Scientific (Phenom). Glassdoor not checked (owner). First GitHub run (2026-12-25, 18:59 UTC, 27 min 34 s of 40): all 8 read, 11 alerts.
      Fujitsu: its robots.txt forbids `/services/`, the path of the job search the bot reads; owner, 2026-12-25: "Keep reading Fujitsu". Said for Fujitsu only.
      Dassault: its "Experience level" field is not used when the text states no years (the label and figure are on separate lines); such a job would pass as "unspecified". None today.
    - **SuccessFactors sites with 10 jobs a page** were read only in part (McDonald's: 10 of 18). Fixed in `src/adapters/successfactors.py`. HSBC, Nomura and ExxonMobil gave
      the same jobs before and after. The other 18 sites read this way could not be reached from the cloud; Hero MotoCorp and SKF had exactly 10 jobs in `state/health.json`,
      so they might have been cut short too; in the first run after the fix they had 8 and 10, so they were not.
    - Big consulting and IT-services firms that are not Indian (EY, Deloitte, Capgemini, Cognizant, NTT DATA, DXC ...) hire many security people in India: owner to decide (Accenture is off).
    - **List of companies not in the bot brought up to date (2026-12-26, owner: "Keep that file very updated"):** `config/dropped_companies.md` now opens with an overview by
      reason, section 5 gives the exact reason per company, and the finder's "not found" names are listed. `tests/test_dropped_companies.py` fails when it goes stale: update the
      file in every PR that adds, looks at or drops a company. See item 28 for what came next.

28. **Searching the job systems for India security jobs (2026-12-26, owner: "let's now start working on adding more companies"): `config/dropped_companies.md` section 6.7.**
    - Web searches limited to one job system at a time ("security engineer Bengaluru" on jobs.lever.co, myworkdayjobs.com ...) find companies by their real jobs. This works better
      than trying names: use it again with other job titles and cities.
    - **20 added**, all on GitHub: UltraViolet Cyber, Beghou Consulting, AHEAD, Onit (Lever), Juniper Square, qlub, Ema, Ambient.ai (Ashby), Skild AI, Talkdesk, Truveta,
      Cordance, Clearwater Security (Greenhouse), Intuitive Surgical, Smiths Group, Sopra Steria, Nielsen (SmartRecruiters), UKG (Eightfold), Merck KGaA (Phenom), DTCC (Oracle).
      Read live by Claude, not yet run on GitHub. Glassdoor not checked (owner). The four on SmartRecruiters add about 300 page reads, an estimated 4 minutes a run: watch the 40-minute limit.
    - **PC finder, fourth run (35 exact Workday boards from real job links; section 6.8): 18 added** (563 enabled): Fresenius Medical Care, Optiv, Teleperformance, CorroHealth, Owens & Minor, News Corp (Dow Jones), Revantage, CSG, Ensono, Comscore, Aliaxis (Ashirvad), Arete, Barry-Wehmiller, Omnissa, Procore, Evolent, NTT Global Data Centers, Sagility (owner: "Add Sagility").
      Glassdoor not checked (owner). Not yet scanned on the PC; each gets the 14-day first look there. The finder now reads an exact board (`host/board` after the "|" in
      `config/find_list.txt`, `read_workday` in `scripts/find_companies.py`), because guessing had missed some.
    - **Consulting firms added (owner, 2026-12-26: "Add consulting firms", asked about EY, Deloitte, KPMG and Capgemini by name):** five entries, Deloitte has two sites. Accenture
      and Capco stay out. EY, both Deloitte sites and Capgemini show no posting dates, so all their matching jobs count as new in the first run (about 80 alerts, 60 a run), and again about every 30 days while listed. EY posts
      many jobs under one title: copies with the same title and city become one alert with one link (`src/dedupe.py`).
    - The SuccessFactors reader opened at most 30 job pages a run; at EY 74 of 93 matching jobs then passed with no experience check. Now 200 (`MAX_DETAILS`); Avature 100, was 30.
      Still limited: at most 225 results are read per search word, so on 2026-12-26 the bot never saw 4 security-titled India jobs at EY and 11 at Deloitte South Asia (found by review).
    - Run time estimate with these: 31 to 33 minutes of 40. SmartRecruiters (one host, 0.8 s a page) decides it: no more companies on it without making that faster.
    - Owner to decide: Cognizant, NTT DATA, DXC (not Indian), and Brillio (maybe Indian).

## 7. Standing rules (from the owner; non-negotiable)

1. **No made-up facts.** Before saying how the bot behaves, read the code or a test in that session
   and name the file. Read every code path, not one. Anything not checked is labelled "not checked".
   A theory is called a theory. Build readers from real saved pages/responses, never from summaries.
2. **Do exactly what the owner asked.** If a rule could be read more widely, ask first; never widen
   it on your own (ISSUES_LOG P7). Never change a matching rule without the owner's OK (#47).
3. **Never edit `.github/workflows/scrape.yml`.** Only the owner edits it, through the GitHub website.
4. **Secrets:** the Telegram token never goes into any chat, file or commit. The repo is public.
5. No LinkedIn, nothing behind a login. robots.txt as in REQUIREMENTS.md.
6. Glassdoor ratings from any AI are never accepted; the owner checks them himself.
7. Work flow: AI pushes a branch and opens a PR; the owner merges. Never run the workflow on a branch.
   Never edit `state/*`, `tracker.xlsx` or `docs/index.html` by hand; only the bot's runs write them.
   Full tests must pass (`python3 -m pytest -q`); the code must also work on Python 3.11 (PC 3.11.8)
   and 3.12 (GitHub). Every behaviour change gets a test that fails on the old code.
8. Independent check: before a PR goes to the owner, a reviewer that did not write it (a separate
   Claude agent or ChatGPT, see `AGENTS.md`) checks every claim in the PR text against the code.
9. Brutally honest, plain English, ask before assuming. The owner is not a coder: exact commands and
   click steps.

## 8. Commands the owner uses (Windows Command Prompt)

```
cd /d "X:\job sentinal\repo"
git pull
"X:\job sentinal\repo\scripts\pc\run_on_pc.bat"        (scan of the 198 PC companies)
"X:\job sentinal\repo\scripts\pc\validate_on_pc.bat"   (test config\candidates.yaml)
"X:\job sentinal\repo\scripts\pc\audit_on_pc.bat"      (why Workday companies show 0)
```
GitHub manual run: repo -> Actions -> Job Sentinel -> Run workflow (on `main` only).
