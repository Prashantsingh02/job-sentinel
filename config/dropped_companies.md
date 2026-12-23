# Dropped companies

Every company taken off the bot's candidate list, plus the companies looked at and never added. The owner asked
for this on 2026-12-23: "we should keep a track of all the companies that we have dropped so far".

**Add a line here in the same PR as every future drop.**

## How this list was built

Sources:
- the full git history of `config/companies.yaml` and `config/candidates.yaml`;
- `HANDOFF.md` and `ISSUES_LOG.md`;
- the notes written when each entry was removed.

How to read the "Decided by" column:
- **Owner, reason not recorded:** the owner dropped it without a reason being written down. The last result is
  given instead.
- **Claude:** the note was written by Claude at the time, with no owner decision recorded.

Not counted as drops: a second address for a company that is live by another route (entries named
"[site]", "[wd-sitemap]", "[oracle]" and similar), renames (Clari -> "Clari (Salesloft)"), and companies moved
to `config/detect_list.txt` (Wabtec, FedEx, Eli Lilly, Skyhigh Security).

## 1. Dropped (were candidates, removed)

| Company | Dropped | Decided by / reason | Last result before the drop | PR |
|---|---|---|---|---|
| Kyndryl | 2026-12-09 | Claude: parked ("check later") | 0 jobs on its Workday site (site name or tenant may differ) | #20 |
| Kyndryl Early Careers | 2026-12-09 | Claude: parked ("check later") | 0 jobs on its Workday site | #20 |
| Dell Technologies | 2026-12-09 | Claude: parked; every route blocks the bot | Workday 422, Oracle refuses the feed, sitemap 403 | #28 |
| IBM | 2026-12-09 | Claude: parked | careers.ibm.com gave the bot an empty page | #32 |
| BNP Paribas | 2026-12-09 | Claude: parked. Later note: group.bnpparibas answers "Access Denied" to automated tools | Guessed Avature address 404 | #32 |
| L3Harris | 2026-12-09 | Claude: left out; US defence roles needing clearance | Passed validate (sitemap) | #40 |
| Siemens Energy | 2026-12-09 | Claude: parked. Later note: its jobs are on jobs.siemens.com (Siemens, live) | Guessed Avature address 404 | #40 |
| Lockheed Martin | 2026-12-09 | Claude: left out | Eightfold site works but has 0 India jobs | #42 |
| John Deere | 2026-12-09 | Claude: parked | Guessed host deere.eightfold.ai does not exist | #42 |
| Vantor | 2026-12-22 | Owner: US security clearance jobs not wanted | - | #62 |
| Expeditors | 2026-12-22 | Owner ("Drop Expeditors"); noted at the time as a logistics service company | - | #64 |
| Fitch Group | 2026-12-22 | Owner, reason not recorded | SuccessFactors layout not recognised | #71 |
| Seagate | 2026-12-22 | Owner, reason not recorded | SuccessFactors layout not recognised | #71 |
| New York Life | 2026-12-22 | Owner, reason not recorded | SuccessFactors layout not recognised | #71 |
| Singtel | 2026-12-22 | Owner, reason not recorded | SuccessFactors layout not recognised | #71 |
| Hyundai Motor India | 2026-12-22 | Owner, reason not recorded | SuccessFactors layout not recognised | #71 |
| Tata Digital (Tata Neu) | 2026-12-22 | Owner, reason not recorded | HTTP 404/410 | #71 |
| Upstox | 2026-12-22 | Owner, reason not recorded | Lever 404 | #71 |
| CyberArk | 2026-12-22 | Owner (on his drop list), reason not recorded. Claude's note then: being bought by Palo Alto Networks (live); whether the deal closed was not checked | SmartRecruiters 0 | #71 |
| Balbix | 2026-12-22 | Owner agreed: the Lever board `safe` he suggested is SAFE Security (already live) | Lever 404 | #71 |
| Netflix | 2026-12-22 | Owner accepted Claude's suggestion: its site refuses the bot | Eightfold HTTP 403 | #71 |
| Air India | 2026-12-23 | Owner, reason not recorded | SuccessFactors layout not recognised, also after the reader was extended | #73 |
| Schaeffler | 2026-12-23 | Owner, reason not recorded | SuccessFactors layout not recognised, also after the reader was extended | #73 |
| Tata AutoComp | 2026-12-23 | Owner, reason not recorded | SuccessFactors layout not recognised, also after the reader was extended | #73 |
| Axis Max Life Insurance | 2026-12-23 | Owner, reason not recorded | SuccessFactors layout not recognised, also after the reader was extended | #73 |
| Confluent | 2026-12-23 | Owner, reason not recorded | Ashby 0. Bought by IBM; its jobs are on IBM's site, which gives the bot an empty page | this PR |
| Lookout | 2026-12-23 | Owner, reason not recorded | Greenhouse 0 (right board, no open roles) | this PR |
| McAfee | 2026-12-23 | Owner, reason not recorded | Workday 0; careers.mcafee.com timed out | this PR |
| Highspot | 2026-12-23 | Owner, reason not recorded | Lever 0 (right board, no open roles) | this PR |
| Sandisk | 2026-12-23 | Owner, reason not recorded | Avature layout not read | this PR |
| CommScope | 2026-12-23 | Owner, reason not recorded | SuccessFactors 0 with the India search | this PR |
| Dynatrace | 2026-12-23 | Owner, reason not recorded | SuccessFactors HTTP 404/410 | this PR |
| Lupin | 2026-12-23 | Owner, reason not recorded | SuccessFactors 0 with the India search | this PR |
| Tata Electronics | 2026-12-23 | Owner, reason not recorded | SuccessFactors 0 with the India search | this PR |

The last nine were zero or failing in the validate runs of 2026-12-22 and 2026-12-23 (HANDOFF §6 items 11 and 17; ISSUES_LOG rows 68 and 69).
That is a fact about those runs, not the owner's stated reason.

Netflix was also taken off once before, on 2026-12-21 (#61), and added back on 2026-12-22.

## 2. Looked at, never added

| Company | Date | Decided by / reason | PR |
|---|---|---|---|
| Boeing | 2026-12-08 | Claude: 3 India jobs, none in security | #18 |
| General Motors | 2026-12-08 | Claude: 4 India jobs | #18 |
| McKesson | 2026-12-08 | Claude: 1 India job | #18 |
| Brookfield | 2026-12-09 | Not recorded who decided: 5 India jobs | #28 |

## 3. Not dropped, listed for completeness

- **Disabled but kept in `config/companies.yaml`.** These have `enabled: false`, with the reason in a comment next to
  each: Zscaler, Accenture, Abnormal Security, Atlassian, Nutanix, HashiCorp, Rippling, Splunk (Cisco),
  Lacework (Fortinet), ServiceNow, Chargebee.
- **Still open on `config/detect_list.txt`.** Wabtec, FedEx, Eli Lilly and Skyhigh Security, among others. Skyhigh
  was noted as "not added" in #69 because the detector found Trellix's Workday board. It is still on the
  detect list to check whether Skyhigh posts its jobs there.
- **Parked and never a candidate.** Goldman Sachs (robots.txt allows no job listing) and BMW (site hung). Notes
  are in the comments at the end of `config/candidates.yaml`.
