# Requirements: what counts as a match

Source of truth for filtering. If the code and this file disagree, this file wins and the code is a
bug. Only the owner changes these decisions. Last updated 2026-12-10 (moved into the repo from
`X:\job sentinal\shared\REQUIREMENTS.md`; personal background kept off this public repo).

## Decided

| Rule | Value | Where in code |
|---|---|---|
| Experience | Minimum required <= **3 years**. No experience stated: keep, tag "unspecified" | `experience_check`, `src/matcher.py`; `max_experience_years` in `config/settings.yaml` |
| Location: accept | Any role in India (onsite, hybrid, remote) | `location_ok`, `src/matcher.py` |
| Location: accept | Remote open to India / APAC / worldwide / anywhere. Remote with no region stated is kept, tagged "region unclear" | same |
| Location: reject | Remote locked to US, Canada, EMEA, UK, LATAM, ANZ or another non-India region; US work authorization, citizenship or security clearance required | same |
| Ranking | Remote > remote (region unclear) > hybrid > onsite | `Matcher.evaluate` |
| Reject titles | VP, Vice President, Director, Executive, Head of, Chief, Principal, Distinguished, Fellow | `DEFAULT_EXCLUDE_TITLE_PATTERNS` |
| Exception | **Macquarie**: "Executive" is a job grade there, not leadership, so it does not reject (approved 2026-12-09). "Executive Director" and "Account Executive" still reject | `_GRADE_EXECUTIVE_COMPANIES` |
| Reject functions | Sales: Account Executive/Manager/Director, Business Development, BDR/SDR, Sales Engineer, Solutions Engineer (pre-sales), Customer Success Manager | `DEFAULT_EXCLUDE_TITLE_PATTERNS` |
| Reject companies | Zscaler (all postings) | `exclude_companies` in settings.yaml |
| Companies | Only companies in `config/companies.yaml`. Glassdoor >= 4.1, checked by the owner on glassdoor.com; AI-supplied ratings never accepted. **Not enforced in code and not recorded per company yet.** | none |
| Freshness | GitHub runs: jobs with a known date older than 14 days are not sent. PC runs: only jobs posted since the day before the last PC run (max 14 days) | `FRESH_DAYS`, `pc_cutoff` in `src/main.py` |
| Output | Telegram message per job (company, title + link, location with work-mode tag such as "india · remote", matched keywords, experience, posted date when known) + Excel of the run; daily digest Excel. No full job descriptions | `src/notifier.py`, `src/tracker.py`, `src/digest.py` |

## Keywords (`config/settings.yaml`, profile `cybersecurity`)

**Product codes**: count if in the title, or in the description when the title is a technical role
(engineer, consultant, analyst, specialist, architect, admin, developer, technician, support,
operations, devops, SRE). Whole-word match only.

| Code | Meaning / note |
|---|---|
| ZIA, ZPA | Zscaler Internet / Private Access |
| UVM | Unified Vulnerability Management. From a description it only counts with vulnerability / Zscaler / exposure-management wording (chip design uses "UVM" for something else) |
| ZTNA, SWG, CASB, DLP | Added 2026-12-09 (set C) |

**Phrases**: count if in the title, or in the description when the title is a security role.

security engineer, vulnerability management, exposure management, vulnerability analyst, SASE,
Security Service Edge (never bare "SSE": usually means Senior Software Engineer), SOC analyst,
security analyst, cyber security, cybersecurity, information security, infosec, security
architect, network security, cloud security, application security, AppSec, security operations,
zero trust, firewall, secure web gateway, web proxy (never bare "proxy": "Proxy Voting Analyst").

**Not wanted (owner, 2026-12-09):** set B (penetration testing, threat research/intelligence, IAM,
GRC, incident response) and set D (technical support roles at security companies: never).

## Undecided
- One-time 14-day catch-up for jobs that were open before the first PC run (ISSUES_LOG #35).
- Glassdoor >= 4.1: how to record and enforce it.
