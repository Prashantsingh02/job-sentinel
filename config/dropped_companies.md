# Dropped companies

Every company taken off the bot's list, or looked at and not added. The owner asked for this on 2026-12-23:
"we should keep a track of all the companies that we have dropped so far".

**Add a line here in the same PR as every future drop.**

Sources: git history of `config/companies.yaml` and `config/candidates.yaml`, `HANDOFF.md` and `ISSUES_LOG.md`.
"Reason not recorded" means the owner dropped it without a reason being written down; the last validate
result is given instead. Nothing here is guessed.

## 1. Dropped (was a candidate, now removed)

| Company | Dropped | Reason | Last result before the drop | PR |
|---|---|---|---|---|
| Vantor | 2026-12-22 | Owner: jobs need US security clearance, not wanted | - | #62 |
| Expeditors | 2026-12-22 | Owner: logistics service company | - | #64 |
| Fitch Group | 2026-12-22 | Owner; reason not recorded | SuccessFactors layout not recognised | #71 |
| Seagate | 2026-12-22 | Owner; reason not recorded | SuccessFactors layout not recognised | #71 |
| New York Life | 2026-12-22 | Owner; reason not recorded | SuccessFactors layout not recognised | #71 |
| Singtel | 2026-12-22 | Owner; reason not recorded | SuccessFactors layout not recognised | #71 |
| Hyundai Motor India | 2026-12-22 | Owner; reason not recorded | SuccessFactors layout not recognised | #71 |
| Tata Digital (Tata Neu) | 2026-12-22 | Owner; reason not recorded | HTTP 404/410 (site moved or not SuccessFactors) | #71 |
| Upstox | 2026-12-22 | Owner; reason not recorded | Lever 404 | #71 |
| CyberArk | 2026-12-22 | Owner: now part of Palo Alto Networks (live) | SmartRecruiters 0 | #71 |
| Balbix | 2026-12-22 | The suggested Lever board `safe` is SAFE Security (already live); owner agreed to drop | Lever 404 | #71 |
| Netflix | 2026-12-22 | Owner: its site refuses the bot | Eightfold HTTP 403 | #71 |
| Air India | 2026-12-23 | Owner: still failing after the reader was extended | SuccessFactors layout not recognised | #73 |
| Schaeffler | 2026-12-23 | Owner: still failing after the reader was extended | SuccessFactors layout not recognised | #73 |
| Tata AutoComp | 2026-12-23 | Owner: still failing after the reader was extended | SuccessFactors layout not recognised | #73 |
| Axis Max Life Insurance | 2026-12-23 | Owner: still failing after the reader was extended | SuccessFactors layout not recognised | #73 |
| Confluent | 2026-12-23 | Owner: zero or failing on two or more validate runs | Ashby 0 (bought by IBM; jobs on IBM's site, which gives the bot an empty page) | this PR |
| Lookout | 2026-12-23 | Owner: zero or failing on two or more validate runs | Greenhouse 0 (board right, no open roles) | this PR |
| McAfee | 2026-12-23 | Owner: zero or failing on two or more validate runs | Workday 0; careers.mcafee.com timed out | this PR |
| Highspot | 2026-12-23 | Owner: zero or failing on two or more validate runs | Lever 0 (board right, no open roles) | this PR |
| Sandisk | 2026-12-23 | Owner: zero or failing on two or more validate runs | Avature search with India filter (a guess) | this PR |
| CommScope | 2026-12-23 | Owner: zero or failing on two or more validate runs | SuccessFactors 0 with the India search | this PR |
| Dynatrace | 2026-12-23 | Owner: zero or failing on two or more validate runs | SuccessFactors HTTP 404/410 | this PR |
| Lupin | 2026-12-23 | Owner: zero or failing on two or more validate runs | SuccessFactors 0 with the India search | this PR |
| Tata Electronics | 2026-12-23 | Owner: zero or failing on two or more validate runs | SuccessFactors 0 with the India search | this PR |

## 2. Looked at, never added

| Company | Date | Reason | PR |
|---|---|---|---|
| Lockheed Martin | 2026-12-09 | Eightfold site works but has 0 India jobs | #54 (first in git) |
| L3Harris | 2026-12-09 | Passed validate but left out: US defence roles needing clearance | #54 (first in git) |
| Boeing | not recorded (by 2026-12-10) | 3 India jobs, none security | #54 (first in git) |
| General Motors | not recorded (by 2026-12-10) | 4 India jobs | #54 (first in git) |
| McKesson | not recorded (by 2026-12-10) | 1 India job | #54 (first in git) |
| Brookfield | not recorded (by 2026-12-10) | 5 India jobs | #54 (first in git) |
| Skyhigh Security | 2026-12-22 | The detector found Trellix's Workday board (Trellix is live) | #68 |

## 3. Not dropped, listed for completeness

- **Disabled but kept in `config/companies.yaml`** (`enabled: false`, reason in a comment next to each): Zscaler,
  Accenture, Abnormal Security, Atlassian, Nutanix, HashiCorp, Rippling, Splunk (Cisco), Lacework (Fortinet),
  ServiceNow, Chargebee.
- **Parked:** companies with no permitted or working way to read their jobs (Dell, Goldman Sachs, BMW, BNP
  Paribas, IBM, Kyndryl and others). They are noted in the comments at the end of `config/candidates.yaml`.
- **Still being looked for:** companies on `config/detect_list.txt`. They are not dropped.
