# Requirements: what counts as a match

Source of truth for filtering. If the code and this file disagree, this file wins and the code is a
bug. Only the owner changes these decisions. Last updated 2026-12-25 ("MDR analyst" titles; 2026-12-22: re-alert on a new posting date; US security clearance rule added; 2026-12-21 threat-research title rule; other rules checked against the
code on `main` at commit 689d322).

## Decided

| Rule | Value | Where in code |
|---|---|---|
| Experience | Minimum REQUIRED <= **3 years**. If a job gives an overall or total figure and a smaller relevant one, the overall one counts (owner, 2026-12-25). "Preferred" years never reject a job; they are shown in the note, e.g. "unspecified (5+ yrs preferred)". No experience stated: keep, tag "unspecified" (owner, 2026-12-10) | `experience_check`, `src/matcher.py`; `max_experience_years` in `config/settings.yaml` |
| Short job text | If a job passed with experience "unspecified" and the board gave under 600 characters of text, the bot opens the job's own page and judges again, at most 10 pages per company per run. A short text that states the years is not re-checked | `needs_detail`, `MIN_DESCRIPTION_CHARS`, `src/matcher.py`; `src/enrich.py` |
| Senior-sounding titles | Senior, Sr., Lead, Leader, Staff, Expert with no stated experience: **kept**, tagged "senior-sounding title — verify" (owner, 2026-12-10: some Staff roles ask only 1-2 years) | `_SENIOR_TITLE`, `experience_check` |
| Location: accept | Any role in India (onsite, hybrid, remote) | `location_ok`, `src/matcher.py` |
| Location: accept | Remote open to India / APAC / worldwide / anywhere. Remote with no region stated is kept, tagged "region unclear" | same |
| Location: reject | Remote locked to US, Canada, EMEA, UK, LATAM, ANZ or another non-India region. For remote jobs outside India also: work authorization required for US / Canada / UK / EU / Australia / New Zealand, US citizenship, green card, or security clearance (not applied to India-located jobs) | same |
| Ranking | Remote > remote (region unclear) > hybrid > onsite | `Matcher.evaluate` |
| Reject titles: leadership | VP / SVP / EVP / AVP, Vice President, Director, Executive, Head of, Chief, Principal, Distinguished, Fellow | `DEFAULT_EXCLUDE_TITLE_PATTERNS`, `src/matcher.py` |
| Reject titles: managers | Manager / Managers / Mgr, Tech Lead / Tech-Lead / Technical Lead / Technical Leader (owner, 2026-12-10). Whole word: "Vulnerability Management Analyst" and "Managed Security …" are kept | same |
| Reject titles: support | Exactly "Technical Support", "Escalation Engineer", "Customer Success Engineer" (owner, 2026-12-10). Nothing broader: "Security Analyst", "Support Analyst", "Support Engineer", "Help Desk", "TAC" titles are NOT rejected by this rule | same |
| Reject titles: sales | Sales, Account Executive/Manager/Director, Business Development, BDR/SDR, Customer Success Manager, Solutions Engineer (pre-sales) | same |
| Reject titles: offensive security | Penetration testing / Pen test / Pentest, Ethical hacking, Red team, Offensive, Bug bounty, VAPT | same |
| Reject: US security clearance | Any job, any company, any location (India included) whose title or description asks for a US security clearance: TS/SCI, Top Secret(/SCI), Secret or Secret-level clearance, TS clearance, "Clearance: Secret", U.S. / US government / DoD / federal (security) clearance (owner, 2026-12-22: these need US citizenship). Not when negated ("does not require a U.S. security clearance", "Secret clearance not required"). Not when only preferred ("preferred", "nice to have", "a plus"): **owner to decide**. A bare "security clearance" without US wording does not reject an India job (e.g. a Government of India check). Not covered (owner to decide): "Public Trust", "US citizen required" without the word clearance, polygraph, DOE "Q clearance". "Only preferred" means a preferred word in the clearance's own clause with no "required/must" there ("TS/SCI required, AWS a plus" is skipped) | `needs_us_clearance`, `_US_CLEARANCE`, `Matcher.evaluate` |
| Reject titles: threat research | Threat Researcher, Threat Research Engineer/Scientist, (Cyber) Threat Intelligence / Threat Intel Analyst, Malware Researcher/Analyst/Engineer, Malware Reverse Engineer (owner, 2026-12-21, variants included). Threat Hunter, SOC Analyst, Detection Engineer, Incident Response Analyst are NOT rejected by this rule | same |
| Exception | **Macquarie**: "Executive" is a job grade there, not leadership, so it does not reject. "Executive Director" and "Account Executive" still reject | `_GRADE_EXECUTIVE_COMPANIES` |
| Reject companies | Zscaler (current employer; whole-word match on the company name) | `exclude_companies` in `config/settings.yaml` |
| Companies watched | Only enabled companies in `config/companies.yaml`. Switched off on purpose: Zscaler (employer), Accenture (service-based company, owner 2026-12-10), plus 9 others with reasons next to them. Glassdoor >= 4.1, checked by the owner on glassdoor.com; AI-supplied ratings never accepted. **Glassdoor is not enforced in code and not recorded per company.** | none |
| Reposts | Same company + same title already sent in the last 30 days is held back **only if every city in the new posting was already sent**. Any new city is sent. If the cities can't be read ("Multiple Locations", "2 other locations", no city at all), it is sent. Copies in several cities in one run become one alert listing every city (owner, 2026-12-10) | `src/dedupe.py` (`REPOST_DAYS = 30`) |
| Memory of seen jobs | A job is remembered for **30 days** from when it was first seen (owner, 2026-12-22; was 180). After that, if it is still listed, it is treated as new: the freshness rule below keeps it silent when its date is known and older than the window. Sent again (about every 30 days while listed): a job with no date (owner: "a few repeats instead of missing some things"). A job whose only date is a "last changed" date (sitemap `<lastmod>`, Greenhouse `updated_at`) is instead remembered while it is still listed and forgotten 30 days after it was last listed, so a page edit does not re-send it (owner, 2026-12-22; `listed:<id>` keys, `SeenStore.touch`) | `RETENTION_DAYS`, `src/state.py` |
| Re-alert on a new Workday date | A seen job whose RELATIVE date (Workday "Posted Today / Yesterday / N Days Ago", turned into a date) is at least **2 days later** than the later of (the day the job was first seen, the date stored with it) is sent again: a Workday same-id repost (owner, option A, 2026-12-22). Applies to any day-exact relative date; in practice only Workday gives them. The repost's date is then stored, so it alerts once. Normal ageing keeps the same date; "30+ Days Ago", weeks and months never count; a 1-day shift is ignored (timezones). **The 30-day repost rule still applies, so a Workday repost within 30 days of its last alert with the same title and readable cities gets NO alert; this rule mainly adds alerts when the city can't be read ("India", "Multiple Locations"), a new city or title, or a job held back before** | `relative_posted` (`src/dates.py`), `WORKDAY_REPOST_DAYS`, re-alert step in `src/main.py` |
| Re-alert on a new posting date | A job already seen (same company + same job id) is sent again when its posting date is now a LATER real calendar date than the one remembered: a same-id repost (owner, 2026-12-22). Only real posting dates count (relative Workday dates: see the row above): relative text and "last changed" dates (Greenhouse `updated_at` when `first_published` is missing; a sitemap's `<lastmod>`) never do; a sitemap job re-alerts only on its page's own `datePosted`. Jobs seen before this rule get their date remembered silently on the next run (no flood). **The 30-day repost rule above still applies: a same-id repost with the same title and cities within 30 days of its last alert gets NO alert, and its new date is remembered** | `absolute_posted` (`src/dates.py`), `SeenStore.reposted` (`src/state.py`), `Job.date_is_posting` (`src/models.py`, set in `greenhouse.py`, `sitemap.py`), re-alert step in `src/main.py` |
| Freshness | GitHub runs: jobs with a known date older than 14 days are remembered silently, not sent. PC runs: only jobs posted since the day before the last PC run (never more than 14 days back). **First look (owner, 2026-12-25):** a PC company not covered yet gets the last 14 days once; this is also the one-time catch-up for the companies already on the list | `FRESH_DAYS`, `pc_cutoff`, `load_first_look` in `src/main.py` |
| robots.txt | Before opening a single job's own page (job-page reader, sitemap, Avature, SuccessFactors): the ONLY stop is a robots.txt that exists and forbids the page. Missing or unreachable robots.txt = page opened (owner, 2026-12-10). A site asking for a Crawl-delay above 10 s (job-page reader) or 30 s (sitemap) is skipped (owner, 2026-12-10: "the 10-second delay is good enough"). A forbidden page means the job is judged on the board's text alone: still sent if its title matches; a job whose keyword was only on its page is missed; an Avature "Multiple Locations" job is dropped. Fujitsu: its robots.txt forbids the search address the bot reads (`/services/`); kept (owner, 2026-12-25: "Keep reading Fujitsu") | `src/robots.py`, `src/enrich.py`, `src/adapters/sitemap.py`, `avature.py`, `successfactors.py` |
| Output | Telegram message per job (company, title + link, location with work-mode tag, matched keywords, experience note, posted date when known) + Excel of the run; daily digest Excel (with a "Company health" sheet). Email only if Telegram fails (`EMAIL_MODE=always` sends both). No full job descriptions | `src/notifier.py`, `src/tracker.py`, `src/digest.py` |

## Keywords (`config/settings.yaml`, profile `cybersecurity`)

**Product codes** (ZIA, ZPA, unified vulnerability management, ZTNA, SWG, CASB, DLP): count if in the title. In the description
they count when the title is a security role, or when the title is a technical role (engineer,
consultant, analyst, specialist, architect, administrator/admin, developer, technician, support,
operations, devops, SRE) AND a security word (security, cyber, Zscaler, zero trust, threat,
vulnerability, firewall, SASE, SSE, proxy, DLP) is within 150 characters of the code. Whole-word match only.
The short form "UVM" does not count (owner, 2026-12-25): it is also a chip-testing method (Universal Verification
Methodology), and all 10 jobs it had alerted on were chip jobs.
Code: `_SECURITY_TITLE`, `_TECH_TITLE`, `_SECURITY_NEAR`, `Matcher.evaluate` in `src/matcher.py`.

**Phrases**: count if in the title, or in the description when the title is a security role:
security engineer, vulnerability management, exposure management, vulnerability analyst, SASE,
Security Service Edge (never bare "SSE": usually means Senior Software Engineer), SOC analyst,
security analyst, cyber security, cybersecurity, information security, infosec, security
architect, network security, cloud security, application security, AppSec, security operations,
zero trust, firewall, secure web gateway, web proxy (never bare "proxy": "Proxy Voting Analyst").

**Title only** (`title_keywords`): MDR analyst (owner, 2026-12-25). Never counts in the description. Not bare
"MDR": it also means Medical Device Regulation (an "EU MDR Analyst" medical job would still match).

**Not wanted (owner, 2026-12-09):** set B keywords (pentest, threat research, IAM, GRC, as listed in
`config/settings.yaml`) and set D (support roles) are not added as keywords. Support titles are
rejected only as listed in the table above; offensive-security titles as listed above.

## Undecided
- Glassdoor >= 4.1: how to record and enforce it.
- Service companies: only **Indian** service companies are out (owner, 2026-12-25). Accenture was switched off
  on 2026-12-10 and stays off until the owner says otherwise; the rest of the list has not been reviewed.
