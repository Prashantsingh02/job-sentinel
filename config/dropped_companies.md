# Dropped companies

Every company taken off the bot's candidate list, plus the companies looked at and never added. The owner asked
for this on 2026-12-23: "we should keep a track of all the companies that we have dropped so far".

**Update this file in the same PR that adds, looks at or drops a company (owner, 2026-12-26: "Keep that file very updated").** Section 4 lists the 140 companies from the 169-company check.
Section 5 lists every other company that was considered and is not in the bot yet.

## Where things stand (2026-12-26)

Every company that was considered and is not in the bot, by reason. Live companies are in `config/companies.yaml`.

| Group | Companies | Reason | Section |
|---|---|---|---|
| **Rejected** | 42 | dropped or left out on purpose; the reason is next to each (for many only "owner, reason not recorded") | 1, 2, 4.3, Capco in 6.4 |
| **Waiting for something** | 246 | never rejected; what is missing is next to each | 5 |
| **Hires in India, no security role seen** | 316 | has jobs in India, but no security job on the day it was read; look again in mid-January 2027, after the hiring freeze | 6.2 to 6.8 |
| **Unclear** | 3 | JLL (maybe building security), Epiq (document review after data breaches), Brillio (maybe an Indian services firm) | 6.3, 6.5, 6.7 |
| **No India job** | 113 | its job list was read and had no job in India | 4.5, 6.7 |
| **Job list not read** | 13 | blocked, not found or not tried | 4.6 |
| **Job site not found** | 380 | only tried by name on the common job systems, so nothing is known about its India jobs | 6.3, 6.5 |

11 more are in the company file but switched off (section 3). `tests/test_dropped_companies.py` fails when a live company is
still listed here under its own name or one that starts alike, a company stands under two reasons, or a count is wrong.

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
| Upstox | 2026-12-22 | Owner, reason not recorded | Lever 404. Looked at again 2026-12-25: 1 India posting, no security role | #71 |
| CyberArk | 2026-12-22 | Owner (on his drop list), reason not recorded. Claude's note then: being bought by Palo Alto Networks (live); whether the deal closed was not checked | SmartRecruiters 0 | #71 |
| Balbix | 2026-12-22 | Owner agreed: the Lever board `safe` he suggested is SAFE Security (already live) | Lever 404 | #71 |
| Netflix | 2026-12-22 | Owner accepted Claude's suggestion: its site refuses the bot | Eightfold HTTP 403 | #71 |
| Air India | 2026-12-23 | Owner, reason not recorded | SuccessFactors layout not recognised, also after the reader was extended. A web search on 2026-12-25 showed SOC and cloud security jobs on its site (Gurugram) | #73 |
| Schaeffler | 2026-12-23 | Owner, reason not recorded | SuccessFactors layout not recognised, also after the reader was extended | #73 |
| Tata AutoComp | 2026-12-23 | Owner, reason not recorded | SuccessFactors layout not recognised, also after the reader was extended | #73 |
| Axis Max Life Insurance | 2026-12-23 | Owner, reason not recorded | SuccessFactors layout not recognised, also after the reader was extended | #73 |
| Confluent | 2026-12-23 | Owner, reason not recorded | Ashby 0. Bought by IBM; its jobs are on IBM's site, which gives the bot an empty page | #76 |
| Lookout | 2026-12-23 | Owner, reason not recorded | Greenhouse 0 (right board, no open roles). Looked at again 2026-12-25: 1 India posting, no security role | #76 |
| McAfee | 2026-12-23 | Owner, reason not recorded | Workday 0; careers.mcafee.com timed out | #76 |
| Highspot | 2026-12-23 | Owner, reason not recorded | Lever 0 (right board, no open roles) | #76 |
| Sandisk | 2026-12-23 | Owner, reason not recorded | Avature layout not read | #76 |
| CommScope | 2026-12-23 | Owner, reason not recorded | SuccessFactors 0 with the India search | #76 |
| Dynatrace | 2026-12-23 | Owner, reason not recorded | SuccessFactors HTTP 404/410 | #76 |
| Lupin | 2026-12-23 | Owner, reason not recorded | SuccessFactors 0 with the India search | #76 |
| Tata Electronics | 2026-12-23 | Owner, reason not recorded | SuccessFactors 0 with the India search | #76 |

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
- **Still open on `config/detect_list.txt`.** Skyhigh Security, among others (Wabtec and FedEx went live on 2026-12-25; Eli Lilly was read then and showed no security role, 6.5). Skyhigh
  was noted as "not added" in #69 because the detector found Trellix's Workday board. It is still on the
  detect list to check whether Skyhigh posts its jobs there.
- **Parked and never a candidate.** Goldman Sachs (robots.txt allows no job listing) and BMW (site hung). Notes
  are in the comments at the end of `config/candidates.yaml`.

## 4. The 169-company check (owner's four LinkedIn images, 2026-12-24/25)

The owner asked on 2026-12-25 to document all 140 companies that were missing from the bot. The other 29 of the 169 were
already live (26), switched off (Zscaler), dropped (CyberArk) or on the detect list (GitHub).

**The owner has not dropped any of these.** 18 are now in the bot (4.1, 4.2, 4.4); most of the rest have no India job right now.
Checked in the last week of December, a quiet time for hiring: **check again in mid-January 2027** (suggested by Claude).

How they were checked on 2026-12-25: the company's own public job list was read on Greenhouse, Ashby, Lever or
SmartRecruiters where one was found, and run through the bot's rules. Board names were tried by name and checked by eye.
Glassdoor was not checked. Later the same day (owner: "Let's work on the ones that we could not check properly") the job
lists of 36 more were found and read: Comeet, Ashby and Greenhouse boards with the bot's own readers and rules, the
others (own pages, Recruitee, Teamtailor, BambooHR, Station F, Y Combinator) by eye, because the bot has no reader for them.
The 13 in 4.6 and Cathedral still have no job list read, so an India job there could have been missed.

### 4.1 Added to the bot (5)

DigitalOcean, Varonis, Upwind, Coralogix, Exaforce (live since PR #77, 2026-12-25).

### 4.2 Fits the rules, added (3)

Added on 2026-12-25 (owner: "Add all three").

| Company | Job list | Jobs that pass the rules on 2026-12-25 |
|---|---|---|
| Bluebeam (parent Nemetschek) | smartrecruiters `NemetschekSE2`: 17 India jobs | Infosec Engineer (a SOC Analyst job, permanent night shift, Hyderabad, 3-5 years); AI Vulnerability Engineer (Bengaluru, 3+ years) |
| Supabase | ashby `supabase`: 78 jobs, none names India | Product Security Engineer; Detection & Response Lead (senior-sounding). Both "Remote, Global", no years stated |
| Fly.io | lever `fly`: 1 job | Platform Security Engineer (remote; Lever lists the country as US, so India is not confirmed; no years stated, but the posting calls it senior) |

### 4.3 US clearance, citizenship or military work (3)

| Company | Checked | Why not |
|---|---|---|
| Twenty | ashby `twenty`, 38 jobs | US government or military work; no India job |
| Defense Unicorns | ashby `defenseunicorns`, 34 jobs | US government or military work; no India job |
| Cathedral | web search only (searched twice, no careers page found) | US government or military work; no India job |

### 4.4 Has India jobs, none passed the rules, added (10)

Added on 2026-12-25 (owner: add the companies that have any India job, even with no security role open today, because
security jobs may be posted later). India jobs counted again that day before adding: the same ten still have one or more.

| Company | Job list | Jobs | In India | India jobs seen |
|---|---|---|---|---|
| Wispr Flow | ashby `wispr-flow` | 32 | 1 | Technical Support Engineer |
| ElevenLabs | ashby `elevenlabs` | 66 | 6 | Transcription / Subtitling Specialist (Freelance); Dubbing Specialist (Freelance); Deployment Strategist Lead - India; Audiobook Specialists (Freelance); +2 more |
| fal | ashby `fal-ai` | 55 | 1 | Technical Support Engineer - APAC/EMEA |
| CodeRabbit | ashby `coderabbit` | 58 | 4 | Principal Engineer- Backend; Senior Software Engineer - Backend; Product Manager: Console; Account Executive - India (Bengaluru) |
| Apollo.io | ashby `apollo` | 28 | 4 | Senior Software Engineer I; Senior Software Engineer II; Staff Software Engineer; Principal Technical Recruiter |
| ClickHouse | ashby `clickhouse` | 228 | 9 | Senior Infrastructure Engineer - Postgres; Principal Software Engineer - Postgres; Senior Software Engineer - Postgres; Senior Forward-Deployed Engineer - India; +5 more |
| Exa | ashby `exa` | 68 | 1 | Solutions Architect, India |
| Temporal | ashby `temporal` | 98 | 2 | Staff Solutions Architect, Banking; Sales Manager, APJ |
| Nebius | greenhouse `nebius` | 315 | 14 | Data Center - Electrical Design Engineer; Data Center - IT Infrastructure Technical Project Manager (India); Due Diligence & Project Development Manager, Indian; Engineering Manager/Network Team Lead; +10 more |
| NinjaOne | greenhouse `ninjaone` | 154 | 1 | Channel Account Manager - India |

### 4.5 Job list read, no India job on it (106)

| Company | Job list | Jobs | Note |
|---|---|---|---|
| Granola | ashby `granola` | 27 |  |
| Higgsfield AI | ashby `higgsfieldai` | 97 |  |
| Vercel | greenhouse `vercel` | 81 | web search showed finance jobs in India |
| TypeSafe AI | ashby `typesafe-ai` | 19 |  |
| Railway | ashby `railway` | 7 | web search showed remote India engineers; its jobs are remote anywhere, none in security |
| Netlify | greenhouse `netlify` | 2 |  |
| Resend | ashby `resend` | 15 |  |
| Lovable | ashby `lovable` | 72 |  |
| Apify | ashby `apify` | 17 |  |
| Replit | ashby `replit` | 31 | web search showed an India sales job |
| Linear | ashby `linear` | 30 |  |
| Blacksmith | ashby `blacksmith` | 17 |  |
| Juicebox | ashby `juicebox` | 40 |  |
| Fireworks AI | ashby `fireworks` | 101 |  |
| Render | ashby `render` | 48 |  |
| PostHog | ashby `posthog` | 6 | its hiring rules exclude India's time zone |
| HeyGen | greenhouse `heygen` | 22 |  |
| Modal | ashby `modal` | 73 |  |
| Substack | ashby `substack` | 22 |  |
| n8n | ashby `n8n` | 75 |  |
| Perplexity AI | ashby `perplexity` | 152 | one India hiring call in January 2025 |
| Runpod | ashby `runpod` | 15 |  |
| Genspark | ashby `genspark` | 9 |  |
| Meshy | ashby `meshy` | 20 |  |
| Gamma | ashby `gamma` | 18 |  |
| Manychat | ashby `manychat` | 30 |  |
| Scribe | ashby `scribe` | 32 |  |
| Tavily | greenhouse `tavily` | 13 | part of Nebius |
| Town | ashby `town` | 17 |  |
| Baseten | ashby `baseten` | 118 | three security jobs, remote with no region stated, ask 5+ years; a fourth (3+ years) is tied to US/Canada cities |
| C1.ai | ashby `c1` | 18 | web search showed a Hyderabad support job |
| Profound | ashby `profound` | 122 |  |
| Attio | ashby `attio` | 25 |  |
| Parallel | ashby `parallel` | 42 |  |
| WorkOS | ashby `workos` | 29 |  |
| Clay | ashby `claylabs` | 54 |  |
| Ashby | ashby `ashby` | 57 |  |
| incident.io | ashby `incident` | 24 |  |
| Turbopuffer | ashby `turbopuffer` | 9 |  |
| Retell AI | ashby `retell-ai` | 5 | web search showed remote India support jobs |
| LiveKit | ashby `livekit` | 29 | web search showed remote India support jobs |
| Vast.ai | ashby `vastai` | 10 |  |
| Nooks | ashby `nooks` | 61 | greenhouse `nooks` is another company |
| Sanity | ashby `sanity` | 35 |  |
| Rillet | ashby `rillet` | 46 |  |
| Clerk | ashby `clerk` | 1 |  |
| Stedi | ashby `stedi` | 28 |  |
| E2B | ashby `e2b` | 19 |  |
| PlanetScale | greenhouse `planetscale` | 6 | web search showed an India software job |
| Runlayer | ashby `runlayer` | 23 |  |
| HiddenLayer | greenhouse `hiddenlayer` | 20 |  |
| Daylight | greenhouse `daylightsecurity` | 34 |  |
| depthfirst | ashby `depthfirst` | 28 |  |
| Obsidian Security | greenhouse `obsidiansecurity` | 20 |  |
| TENEX.AI | ashby `tenex` | 45 |  |
| Armadin | ashby `armadin` | 38 |  |
| Glow Security | ashby `glow` | 27 |  |
| Eye Security | ashby `eye-security` | 33 |  |
| UpGuard | ashby `upguard` | 10 | web search showed India support jobs |
| WitnessAI | ashby `witnessai` | 11 |  |
| Irregular | ashby `irregular` | 7 |  |
| Doppel | ashby `doppel` + greenhouse `doppel` | 45 | security jobs are US or Canada only; an India SOC Analyst job existed before |
| Island | greenhouse `island` | 24 | web search showed a remote India Technical Account Manager |
| Exein | greenhouse `exeinspa` | 6 |  |
| Horizon3.ai | ashby `horizon3ai` | 179 |  |
| Keyfactor | greenhouse `keyfactorinc` | 32 |  |
| Quantifind | greenhouse `quantifind` | 10 |  |
| Elliptic | ashby `elliptic` | 21 |  |
| Cloaked | ashby `cloaked` | 11 |  |
| Cape | ashby `cape` | 28 |  |
| Paper | own page `paper.design/careers` | 4 | remote or San Francisco; sales, marketing, community, design |
| Manus | own page `careers.manus.im` | 26 | Security Engineer asks 5+ years; the page names no location |
| Base44 | own page `base44.com/careers` | 41 | US, Tel Aviv, London |
| Browserbase | greenhouse `browserbaseinc` | 17 | San Francisco |
| HeyReach | own page `heyreach.io/careers` | 0 | only an open application ("write your own job description") |
| Windsor.ai | teamtailor `windsorai` | 4 | Europe, Turkey, Australia, New Zealand; no security job |
| Metricool | teamtailor `careers.metricool.com` | 1 | a sales job |
| SMTP2GO | own page `smtp2go.com/jobs` | 0 | "All roles are currently filled" |
| Daytona | own page `daytona.io/careers` | 11 | San Francisco or Croatia |
| Mobbin | ashby `mobbin.com` | 5 | Security & Compliance Lead is Singapore or remote within 3 hours of UTC+8 (India is 2.5 hours away), a lead job, posted 2026-11-05; the bot's location rule does not accept it |
| Screen Studio | own page `screen.studio/jobs` | 1 | software engineer |
| Instantly | own page `instantly.ai/careers` | 7 | remote, countries not stated; no security job |
| Aikido | recruitee `aikidosecurity` | 81 | security jobs are in Ghent, London, San Francisco, Chicago and Singapore. The India sales jobs the web search showed are gone |
| Cal.com | own page `cal.com/jobs` | 0 | "No open positions" |
| Sendblue | Y Combinator page only | 3 | New York or remote US |
| Upstash | own page `upstash.com/careers` | 1 | Cloud/SRE engineer, work from anywhere, 3+ years; not a security job |
| Superwhisper | own page `superwhisper.com/careers` | 2 | remote or Toronto; no security job |
| Method Security | ashby `method.security` | 16 | New York and Washington |
| Corma | Station F page | 8 | Paris |
| Sentra | comeet `sentra/87.00B` | 19 |  |
| Onyx Security | comeet `onyxsecurity/BA.005` | 15 | US and Israel |
| XBOW | ashby `xbowcareers` | 5 | one marketing job is listed as Global, but its text says US Remote |
| Dream | comeet `dreamgroup/99.002` | 35 | all in Israel |
| Oligo | comeet `oligosecurity/5A.00B` | 6 | all in Tel Aviv |
| Oasis Security | greenhouse `oasissecurity` | 0 | the board is empty |
| Zenity | comeet `zenity/19.000` | 21 |  |
| Vega | comeet `vega/C9.009` | 32 | US, Israel, London, Europe |
| Straiker | own page `straiker.ai/careers` | 9 | US or Canada (one customer engineering job says "Remote" with US cities preferred); web search: its website also names a Bengaluru office |
| Cyera | comeet `cyera/17.008` | 241 | Asia-Pacific jobs are in Australia and Singapore only |
| Alice | comeet `activefence/D5.005` | 32 | five freelance jobs are remote with no country named (AI red team, cyber threat and others); none passes the rules |
| ThreatLocker | own page `threatlocker.com/company/careers` | 34 | Orlando, Reading, Dublin, Dubai, Brisbane. Its old greenhouse board is gone |
| Neo | own page `neo.ai/careers` | 22 | US and Tel Aviv. Its old greenhouse board is gone |
| Ent | ashby `ent-security` | 15 | "Remote", but every posting says it hires remotely across North America. The rules would pass the AI Engineer job by mistake, because the location says only "Remote" |
| LeapXpert | bamboohr `leapxpert` | 7 | US, Singapore, Vietnam |
| Claroty | comeet `claroty/F2.004` | 40 | the India Product Support Engineer job the web search showed is gone; that title is open in the UK only |
| WeTransfer | owner Bending Spoons' page `opportunities.bendingspoons.com` | 111 | read from the page's embedded data. Five Security engineer jobs: Milan, London, Madrid, Warsaw, US. India is not on its list of countries for remote work |

### 4.6 Job list not read (13)

| Company | What is known (no India security job seen at any of them) |
|---|---|
| SpaceXSI | its site (x.ai) blocks automated reading; its old greenhouse board is gone. Web search: one posting names India as an office country; field and deployment roles only |
| CapCut | not tried. Web search: parent ByteDance hires in Gurugram, no CapCut or security job seen |
| DeepSeek | not tried. Web search: China |
| DataForSEO | no careers link found on its site; web search found nothing |
| Neon | part of Databricks, which is already live in the bot; its About page sends people to Databricks jobs (web search) |
| Conductor | its Y Combinator page shows 0 jobs and says "Acquired"; its own page was not opened. Web search: San Francisco |
| DeepInfra | its job page (jobs.gem.com) gave an error (503). Web search: US and Europe |
| Kling AI | not tried. Web search: no India job found |
| OptiSigns | no careers link found on its site. Web search: Vietnam and US |
| Scrape.do | no careers link found on its site; web search found nothing |
| Blackwall | its job site (careers.blackwall.com) was not opened. Web search: Europe |
| Spur Intelligence | its site blocks automated reading. Web search: US and UK remote |
| Kai | its job page (ats.rippling.com) blocks automated reading. Web search: US and UK |

## 5. Considered, not yet added (246)

Companies from the earlier lists (8 to 22 December 2026), plus those that came up in the web searches of 2026-12-25 and 26, that are not in the bot and **were never rejected**: each waits for
something. The owner asked on 2026-12-25 for the companies considered but not added to be in this file. Collected from
`config/detect_list.txt`, `config/candidates.yaml`, `HANDOFF.md` section 6 and PR #68. Whether they hire for security in India was mostly not checked.
Take a company out of here when it goes live or is dropped. SAP was in the "no job site found" group until the owner named it.
73 companies left this list on 2026-12-25 and 29 on 2026-12-26: see section 6.

| Waiting for | How many | Companies | What is needed |
|---|---|---|---|
| Workday board known, but the PC finder got no India jobs from it | 5 | Alight, SHI, Abercrombie & Fitch, Bracco, Tricentis | another look at the board (6.8): it may have no India filter, no India job now, or not answer. The finder does not say which |
| Its site refuses the bot | 14 | Cohesity, Synaptics, MathWorks, Manulife (John Hancock), NatWest, UBS, Safran, American Airlines, IndiGo, Northwestern Mutual, Morningstar, Aon, CBRE, Insight | the site letting automated readers in, or another job list. Not worked around. All answered 403, except Morningstar and CBRE (an empty page with code 202). Security jobs in India came up in web searches for MathWorks, Aon, CBRE and Insight |
| Its careers site is closed or moved for now | 3 | GitHub (India), Keysight Technologies, DocuSign | the site coming back. On 2026-12-25 GitHub and Keysight sent visitors to an "unavailable" / "downtime" page and DocuSign to a "careers update" page |
| The secure connection to its site fails | 4 | HARMAN (Samsung), Zurich Insurance, Principal Financial, Landis+Gyr | the site fixing it, or another address; the bot does not switch the check off. Landis+Gyr's certificate expired in October 2026. HARMAN (Avature, `jobsearch.harman.com`) and Landis+Gyr (SuccessFactors, `careers.landisgyr.eu`): a web search showed security jobs in Bengaluru and Noida on these sites |
| The address tried did not connect | 7 | McGraw Hill, Medallia, AIG, Otis, PIMCO, Sony, Ingersoll Rand | another address: `careers.mheducation.com`, `jobs.medallia.com` and `careers.<name>.com` for the others gave no connection. Ingersoll Rand: a security job in India seen on another job board |
| Careers site opens, no job list the bot can read found on it | 6 | Flipkart, Juspay, MakeMyTrip, MediaTek, HubSpot, Crocs | the address behind the job list. HubSpot: `careers.hubspot.com`. MediaTek and Crocs: the job search itself could not be opened |
| Layout the bot cannot read | 3 | BAE Systems, Schindler, Whirlpool | a reader change, built from a saved page (`cybercareers.baesystems.com`, `job.schindler.com`; `jobs.whirlpool.com` sends its job search to another site) |
| Job list read, no India job that day | 6 | PNC, Deutsche Boerse, lululemon India Tech Hub, Envestnet/Yodlee, iboss, Xerox | another look after the hiring freeze. Deutsche Boerse: a web search showed Hyderabad security jobs on other job boards |
| Security jobs in India seen only on other job boards; own job list not found or not read | 5 | Citco, NCR Atleos, NCR Voyix, Xylem, Atlas Copco | the address of their own job list (web searches of 2026-12-25) |
| Big IT-services firm, not Indian | 3 | Cognizant, DXC, NTT DATA | the owner's yes: on 2026-12-26 he was asked about EY, Deloitte, KPMG and Capgemini by name and had those added (6.7); not about these three. NTT DATA is a Phenom site; Cognizant's site lists its jobs; DXC's job list was not found |
| Job system to be worked out | 46 | Accops, AccuKnox, Aditya Birla Group, Agratas (Tata), AlgoSec, Amdocs, Angel One, Appknox, BSE, CDSL, CoinDCX, Deel, Go Digit Insurance, Gupshup, Gurucul, Indusface, Info Edge (Naukri), InstaSafe, K7 Computing, Kissflow, Mahindra Group, Maruti Suzuki, miniOrange, Netenrich, NPCI, NSE, PhysicsWallah, Pine Labs, Precisely, Quick Heal (Seqrite), Radisys, Reliance Industries, Scalefusion (ProMobi), Securden, Shiprocket, Skyhigh Security, Strobes Security, Tata Power, Tata Steel, Tejas Networks, TotalEnergies OneTech India, Uptycs, Wayfair, Yellow.ai, Zerodha Fund House, Zoho (incl. ManageEngine) | the job system. The PC detector opened their own careers pages on 2026-12-22 (`config/detect_list.txt`), mostly without an answer. Known more: Maruti Suzuki (Phenom: needs its site code), Radisys (SuccessFactors: address), Precisely (Greenhouse: board not found), Wayfair (maybe Avature), Skyhigh Security (the detector found Trellix's board). Possibly Indian service companies, for the owner to decide: Netenrich, Strobes Security, Mahindra Group |
| Jobvite company, address unknown | 2 | Qlik, Versa Networks | an address: the tried Jobvite addresses do not exist |
| Reader for iCIMS | 7 | Avalara, Blackhawk, Hexagon, Liberty Mutual, One Identity/Quest, Rambus, SAS | the bot has no reader for it |
| Reader for Workable | 5 | Fortanix, HyperVerge, Innovaccer, Securin, Seekho | the bot has no reader for it |
| Reader for Trakstar | 3 | Exotel, MoEngage, Whatfix | the bot has no reader for it |
| Reader for Keka | 3 | Jupiter, Scrut Automation, Signzy | the bot has no reader for it |
| Reader for Kula | 4 | Acko, Cashfree, CleverTap, slice | the bot has no reader for it |
| Reader for gr8 People | 2 | Informatica, Teradata | the bot has no reader for it |
| Reader for Rippling | 2 | Kore.ai, RSA Security | the bot has no reader for it |
| Reader for BambooHR | 1 | Securonix | the bot has no reader for it |
| Reader for Taleo | 1 | Radware | the bot has no reader for it |
| Reader for BrassRing | 1 | Edward Jones | the bot has no reader for it |
| Reader for Recruitee | 1 | Lenskart | the bot has no reader for it |
| Reader for Recruiterflow | 1 | CoinSwitch | the bot has no reader for it |
| Reader for PeopleStrong | 1 | Bajaj Finserv | the bot has no reader for it |
| Reader for SenseHQ | 1 | Capillary | the bot has no reader for it |
| Reader for Talent-Soft | 1 | Credit Agricole CIB | the bot has no reader for it |
| Only on job boards | 17 | Akto, Albertsons, apna, Best Buy, CarDekho, Cars24, Cyble, Darwinbox, IDfy, Intellect Design, M2P, Nucleus, Rapido, Seclore, Sequretek, Yes Bank, Zepto | no job site of their own was found. Sequretek is also a managed security firm (possible rule break) |
| No job site found, list of 83 | 10 | Citizens Financial Group, HCA Healthcare, Lear, Meta Platforms, Paccar, Resideo, Southwest Airlines, Tesla, Textron, Voya Financial | an address; a security job in India was seen on another job board for Tesla |
| No job site found, list of 399 | 69 | AB InBev GCC India, Adani Group, Amagi, Arctera, Ather Energy, AU Small Finance Bank, Automattic, Aviva India, AXA XL, Axis Bank, BharatPe, Bharti Airtel, BigBasket, Booking Holdings, Charter Communications, Costco IT India, Cultfit, Decentro, Delhivery, Dream Sports (Dream11), Eternal (Zomato, Blinkit), Godrej, HDFC Bank, HDFC Life, Hudson River Trading, ICICI Bank, INDmoney, IndusInd Bank, Infoblox, Jefferies, Jio Platforms, Juniper Networks (HPE), Kotak Mahindra Bank, Kraft Heinz, KreditBee, Kroger, LeadSquared, LG Soft India, Linde Global Support Services, LinkedIn, Locus, Millennium, Mizuho Global Services India, N-able, Natixis, Navi, Nestle, Netcore Cloud, Nykaa, Ola (incl. Krutrim), Ola Electric, OLX India, PB Fintech (Policybazaar), Perfios, Pratilipi, Riverbed, RNTBCI (Renault Nissan), Rocketlane, SBI Card, ShareChat, STMicroelectronics, Tata 1mg, ThoughtSpot, Toyota Connected India, TVS Motor, Unacademy, Urban Company, Visteon, Workiva | an address; security jobs in India seen on other job boards: Kotak Mahindra Bank, Bharti Airtel, Jio Platforms, Linde, Visteon |
| Early finder batches, unresolved | 8 | Carlyle, Daimler Truck, Delta Air Lines, Fastenal, Julius Baer, KKR, Raymond James, SS&C | job system unknown or an address not found; security jobs in India seen on other job boards: Daimler Truck, SS&C |
| Phenom site, code missing | 1 | Lumen Technologies | its site code (refNum), not found on the page |
| Held by ChatGPT's review | 1 | Epifi (Fi Money) | reason not recorded |
| Looked at by Claude, left out | 2 | Charles Schwab, Nuveen | Charles Schwab: no India tech centre known; Nuveen: part of TIAA, which is live |

Two more companies in the list of 399 (one on Dayforce, one on Cornerstone) are not named in PR #68.
Possible overlaps with live companies: LinkedIn and GitHub (Microsoft), Booking Holdings (Agoda), Juniper Networks (HPE), Informatica (Salesforce), HARMAN (Samsung).

Refused by their own site (403) but read on Workday from the PC instead: IQVIA and Ciena (live), Eli Lilly and Kimberly-Clark (no security role that day, 6.5).

## 6. New batch looked for by Claude (2026-12-25)

About 590 well-known names that were never considered, plus the companies waiting in section 5, were tried by name on Greenhouse, Ashby, Lever,
SmartRecruiters, and six of them on Jobvite. The owner's rule that day: a company counts if it hires in India and has **at least one security role there, at
any level, even a manager**, because hiring may be frozen now.

### 6.1 Added (25)

| Company | Job system | India postings | An India security role seen |
|---|---|---|---|
| JFrog | Greenhouse `jfrog` | 12 | Team Lead - IR, Cyber Security, SecOps |
| Endor Labs | Greenhouse `endorlabs` | 3 | Senior Security Engineer - Vulnerability |
| Dragos | Greenhouse `dragos` | 3 | Senior Cyber Threat Intelligence Analyst |
| Anaplan | Greenhouse `anaplan` | 36 | Security Engineer III -SOC |
| AQR | Greenhouse `aqr` | 9 | Security Engineer - Associate |
| Point72 | Greenhouse `point72` | 43 | Vulnerability Management Engineer; SOC Manager |
| Rockstar Games | Greenhouse `rockstargames` | 2 | Security Compliance Operations Lead |
| Roblox | Greenhouse `roblox` | 17 | Senior Security Auditor |
| Take-Two | Greenhouse `taketwo` | 4 | Senior Product Security Engineer |
| AppViewX | Greenhouse `appviewx` | 6 | Staff Security Engineer |
| Payoneer | Greenhouse `payoneer` | 35 | Application Security Engineer |
| DigiCert | Greenhouse `digicert` | 3 | Application Security Engineer |
| HighRadius | Greenhouse `highradius` | 31 | Director - Product Security |
| Tower Research Capital | Greenhouse `towerresearchcapital` | 14 | Information Security Engineer III |
| PubMatic | Greenhouse `pubmatic` | 26 | Senior Security Engineer |
| Deliveroo | Greenhouse `deliveroo` | 13 | Security Operations Centre Specialist II |
| Komodo Health | Greenhouse `komodohealth` | 5 | Senior Security Engineer, Product Security |
| HighLevel | Lever `gohighlevel` | 55 | Lead Security Engineer - Penetration Testing & AI Security |
| Airwallex | Ashby `airwallex` | 15 | Senior Product Security Engineer |
| Experian | SmartRecruiters `experian` | 34 | Security Vulnerability Analyst |
| Wabtec | SmartRecruiters `wabtec` | 46 | Staff Security Engineer |
| Eurofins | SmartRecruiters `eurofins` | 333 | Information Security Analyst |
| Barracuda | Jobvite `barracuda-networks-inc` | 13 | Information Security Engineer (Application Security) |
| Aryaka | Jobvite `aryaka` | 8 | Director Engineering, Security |
| Sigmoid | Greenhouse `sigmoid` | 44 | Information Security Manager ( GRC) |

### 6.2 Hires in India, no security role there that day, not added (74)

Worth another look after the hiring freeze. Number = India postings that day. "Security role" was judged by job title.

| Company | Job system | India postings |
|---|---|---|
| AbbVie | SmartRecruiters `abbvie` | 36 |
| Nice | Greenhouse `nice` | 30 |
| OneTrust | Greenhouse `onetrust` | 23 |
| Squarepoint Capital | Greenhouse `squarepointcapital` | 23 |
| Addepar | Greenhouse `addepar1` | 23 |
| Celonis | Greenhouse `celonis` | 20 |
| Inovalon | Ashby `inovalon` | 18 |
| Five9 | Greenhouse `five9` | 17 |
| HackerRank | Greenhouse `hackerrank` | 17 |
| Veeam | Greenhouse `veeamsoftware` | 15 |
| Fivetran | Greenhouse `fivetran` | 15 |
| Nasuni | Greenhouse `nasuni` | 13 |
| Glean | Greenhouse `gleanwork` | 13 |
| Appian | Greenhouse `appian` | 12 |
| ION | Lever `ion` | 12 |
| SGS | SmartRecruiters `sgs` | 12 |
| SolarWinds | Greenhouse `solarwinds` | 12 |
| Progress | Jobvite `progress` | 11 |
| LogicMonitor | Greenhouse `logicmonitor` | 10 |
| Graphcore | Greenhouse `graphcore` | 10 |
| OPSWAT | Greenhouse `opswat` | 9 |
| ZoomInfo | Greenhouse `zoominfo` | 9 |
| Turing | Greenhouse `turing` | 8 |
| Zuora | Greenhouse `zuora` | 8 |
| Britive | Greenhouse `britive` | 8 |
| UiPath | Ashby `uipath` | 8 |
| Toast | Greenhouse `toast` | 8 |
| Verint | Ashby `verint` | 7 |
| 6sense | Greenhouse `6sense` | 7 |
| Netomi | Lever `netomi` | 7 |
| Lyra Health | Lever `lyrahealth` | 7 |
| Plume | Greenhouse `plume` | 7 |
| Springer Nature | SmartRecruiters `springernature` | 6 |
| SingleStore | Greenhouse `singlestore` | 5 |
| Yugabyte | Greenhouse `yugabyte` | 5 |
| LaunchDarkly | Greenhouse `launchdarkly` | 5 |
| KnowBe4 | Greenhouse `knowbe4` | 5 |
| Recorded Future | Greenhouse `recordedfuture` | 4 |
| Vonage | Greenhouse `vonage` | 4 |
| Jump Trading | Greenhouse `jumptrading` | 4 |
| CloudBees | Ashby `cloudbees` | 4 |
| Optiver | Greenhouse `optiverus` | 4 |
| BitGo | Greenhouse `bitgo` | 4 |
| Tala | Lever `tala` | 4 |
| Gigamon | Jobvite `gigamon` | 4 |
| Jumio | Greenhouse `jumio` | 4 |
| Neo4j | Greenhouse `neo4j` | 3 |
| Waymo | Greenhouse `waymo` | 3 |
| Percona | Ashby `percona` | 3 |
| AppsFlyer | Greenhouse `appsflyer` | 3 |
| Sectigo | SmartRecruiters `sectigo` | 3 |
| Forescout | Jobvite `forescout` | 3 |
| Figma | Greenhouse `figma` | 2 |
| Aviatrix | Greenhouse `aviatrix` | 2 |
| Smarsh | Lever `smarsh` | 2 |
| Demandbase | Ashby `demandbase` | 2 |
| Matillion | Lever `matillion` | 2 |
| Mirantis | SmartRecruiters `mirantis` | 2 |
| Binance | Greenhouse `binance` | 2 |
| Yubico | Greenhouse `yubico` | 1 |
| Backblaze | Greenhouse `backblaze` | 1 |
| Group-IB | Greenhouse `groupib` | 1 |
| Ubiquiti | Greenhouse `ubiquiti` | 1 |
| Fastly | Greenhouse `fastly` | 1 |
| Esri | Greenhouse `esri` | 1 |
| Duolingo | Greenhouse `duolingo` | 1 |
| Hasbro | Greenhouse `hasbro` | 1 |
| Arkose Labs | Ashby `arkoselabs` | 1 |
| Hopper | Ashby `hopper` | 1 |
| BioCatch | Lever `biocatch` | 1 |
| Celigo | Greenhouse `celigo` | 1 |
| Qualtrics | Greenhouse `qualtrics` | 1 |
| Nextiva | Greenhouse `nextiva` | 1 |
| Exabeam | Jobvite `exabeam` | 1 |

Veeam's only security title was a sales job; Vonage's (Identity & Numbering Operations) and Appian's (product manager for identity) are not security jobs.

### 6.3 The PC finder's first run (155 names, 34 found)

Large companies with no board under their name on the four systems above, looked for on Workday from the owner's PC on 2026-12-25.

**A security role in India was seen, added (11, owner: "Add the 11"):**

| Company | India postings | An India security role seen |
|---|---|---|
| Genesys | 9 | Senior AI & Cloud Security Architect |
| Duck Creek | 27 | IAM Operations Analyst II |
| Blue Yonder | 75 | Staff Engineer, Security (Cloud Security) |
| o9 Solutions | 40 | SecOps Architect I |
| TD SYNNEX | 93 | AI and Cloud Security Analyst |
| SiFive | 54 | Security Engineer |
| Lattice Semiconductor | 45 | Staff Software Development Engineer (Product Security) |
| ICON plc | 60 | CIAM Engineer |
| Syneos Health | 144 | Principal Security Engineer |
| Revvity | 25 | Infrastructure Security Specialist |
| Veradigm | 44 | IAM Security Engineer |

**Second run the same day, for the 18 the first report could not judge** (it counted every job that mentions "security" in its text and showed
three titles; the finder now counts and lists security titles):

| Result | Companies |
|---|---|
| Added (2, owner: "Add both") | Clarivate (51 India postings; Senior Cyber Security Analyst (SOC)), Smith+Nephew (14; AI Security Engineer, Principal IT Security IAM Developer) |
| Unclear, not added (1) | JLL (549 India postings; three "Security Manager" jobs, maybe building security; not all results were read. On 2026-12-26 again three "Security Manager" jobs, 530 India postings, not all results read; a web search showed cloud security jobs in Bengaluru on its board) |
| No cyber role among the titles seen (1) | GlobalFoundries (85; chip jobs, "SoC" = system-on-chip, and a workplace safety job; not all results were read) |
| No security title that day (14) | Gilead, RingCentral, Automation Anywhere, Manhattan Associates, BlackLine, ReliaQuest, Ingram Micro, Silicon Labs, Electrolux, Fortrea, Labcorp, Agilent, R1 RCM, Viavi Solutions |

Worth another look after the hiring freeze.

**Hires in India, no security job found that day (4):** Stellantis (3 India postings), EnterpriseDB (2), CDW (2), Lego (2).

**Not the real job site (1):** TikTok (SmartRecruiters `bytedance` holds a single HR posting).

**Not found under their name (113):** Panasonic, Mitsubishi Electric, Toshiba, Yokogawa, Daikin, SLB, Technip Energies, Worley, Kuehne+Nagel, DSV, Lufthansa Technik, Emirates, Mondelez, Danone, Heineken, ADM, Philip Morris International, DBS, OCBC, Santander, Rabobank, ABN AMRO, Westpac, Generali, Biogen, Moderna, Home Depot, Ahold Delhaize, Victoria's Secret, Spotify, monday.com, Avaya, 8x8, Garmin, Bose, Volvo Cars, Honda, Equinor, Guidewire, Pegasystems, Kinaxis, Epicor, IFS, Sage, NAVEX, MetricStream, AuditBoard, Imperva, Checkmarx, Acronis, Secureworks, Bitsight, Bitdefender, HID Global, A10 Networks, Aqua Security, Veritas, Venafi, GlobalSign, Netwrix, Silverfort, Invicti, Cequence Security, Traceable, Stellar Cyber, Digital Realty, Two Sigma, Citadel, DRW, Bridgewater, Ubisoft, Activision, Zynga, Marriott, Hilton, IHG, Hyatt, Cushman & Wakefield, Vestas, Arrow Electronics, Gallagher, Paychex, Ceridian, Coursera, ASML, Tokyo Electron, Rivian, Mobileye, Navan, Skyscanner, Travelport, Haleon, Reckitt, Estee Lauder, Mattel, Parexel, Varian, Waters, Bruker, UL Solutions, Cotiviti, Gainwell, Epic, Egnyte, HealthEdge, TK Elevator, Holcim, Enphase Energy, Hillstone Networks, Vertex, Teradyne, Skyworks, Qorvo. (Fujitsu, Syngenta, Kroll and Smiths Group were too, and are live now; BASF is in 6.6, Schindler and CBRE in section 5, Avnet in 6.8.) They may use a job system the finder can't search (Oracle, Eightfold, Avature,
Phenom, iCIMS, SuccessFactors, their own) or another board name.

### 6.4 Big batch: waiting companies and new names (49 added, 2026-12-25)

Owner: "let's work on the companies that are already waiting", "Add a lot more companies". Read live by Claude with the bot's own readers that day: about 1,900 more
names tried on Greenhouse, Lever, Ashby and SmartRecruiters, and about 80 careers sites (addresses mostly from web search).

| Added | Job system | An India security role seen |
|---|---|---|
| HSBC | SuccessFactors `apply.careers.hsbc.com` | Cybersecurity Specialist |
| Nomura | SuccessFactors `careers.nomura.com` | Principal Information Security Specialist |
| ExxonMobil | SuccessFactors `jobs.exxonmobil.com` | Security Platform Developer |
| FedEx | sitemap `careers.fedex.com` | Cyber Security Analyst II |
| Nike | sitemap `careers.nike.com` | Lead Cyber Defense Data Analyst, ITC |
| Cargill | sitemap `careers.cargill.com` | Sr. Consultant, Info Security |
| Equifax | sitemap `careers.equifax.com` | AVP Infosec India |
| GSK | sitemap `jobs.gsk.com` | Senior Engineer, Threat Exposure Management |
| D. E. Shaw | sitemap `www.deshawindia.com` | Network Security Engineer |
| Sutherland | SmartRecruiters `sutherland` | IAM Architect |
| Pearson | sitemap `pearson.jobs` | Senior Specialist, Application Security |
| Cummins | sitemap `cummins.jobs` | Cybersecurity Advisor - Senior |
| Arm | sitemap `careers.arm.com` | Cybersecurity Incident Response Manager |
| Cencora | Phenom `careers.cencora.com` | Analyst II - Information Security |
| DHL | Phenom `careers.dhl.com` | Head of Public Cloud Security & Compliance |
| Zimmer Biomet | Phenom `careers.zimmerbiomet.com` | Network and Security Senior Engineer |
| IDFC FIRST Bank | Phenom `careers.idfcfirst.bank.in` | Network Security Engineer - Firewall |
| Entrata | Lever `entrata` | Vulnerability Management Lead |
| Bazaarvoice | Lever `bazaarvoice` | Senior Staff - Security Engineer |
| Level AI | Ashby `level-ai` | Information Security Engineer |
| Commure | Ashby `commure` | Security Engineer, Threat & Vulnerability Management |
| Sezzle | Greenhouse `sezzle` | Senior Security Engineer, Detection & Response |
| Reltio | Greenhouse `reltio` | Senior Security Engineer |
| OneSpan | Greenhouse `onespan` | IT Security Engineer |
| AlphaSense | Greenhouse `alphasense` | Client Assurance Analyst (Security Questionnaires) |
| ChargePoint | Greenhouse `chargepoint` | Senior Staff Security Architect |
| Cognite | Greenhouse `cognite` | Senior Security Engineer |
| CommerceIQ | Greenhouse `commerceiq` | Security Engineer III |
| Contentstack | Greenhouse `contentstack` | Program Manager - Security |
| FalconX | Greenhouse `falconx` | Senior Software Engineer-Security |
| Netradyne | Greenhouse `netradyne` | Senior Security Analyst |
| Simpplr | Greenhouse `simpplr` | Information Security Manager |
| Wrike | Greenhouse `wrike` | Mid - Senior SOC Analyst |
| Nexthink | SmartRecruiters `nexthink` | Senior Corporate Security Engineer |
| eBay | sitemap `jobs.ebayinc.com` | Netskope Security & Operations Engineer |
| Cyderes | Lever `cyderes` | Consultant I, CyberArk |
| OakNorth | Ashby `oaknorth` | Software Engineer (Application Security) |
| Domino Data Lab | Greenhouse `dominodatalab` | Vulnerability Engineer |
| MoonPay | Lever `moonpay` | Information Security Engineer |
| Redwood Software | Greenhouse `redwoodsoftware` | Workday Security Administrator |
| Suki | Greenhouse `suki` | Security Engineer III - Cloud & AI |
| Syndigo | Greenhouse `syndigo` | Information Security Analyst II |
| Yext | Greenhouse `yext` | Security Data Engineer |
| WPP | Greenhouse `wpp` | Security Threat Hunting Specialist |
| Sixt | SmartRecruiters `sixt` | Security Risk Engineer III |
| Syngenta | SmartRecruiters `syngentagroup` | AI Security Engineer |
| Dr. Reddy's | SmartRecruiters `DrReddysLaboratoriesLimited` | Principal Cyber Defence |
| Chubb | Oracle `fa-ewgu-saasfaprod1.fa.ocs.oraclecloud.com` | Cybersecurity Crypto Engineer |
| onsemi | Oracle `hctz.fa.us2.oraclecloud.com` | SR Security Operations Engineer |

Sutherland and Cyderes are services companies, not Indian ones (only Indian ones are out).

**Left out by the owner ("Keep Capco out"):** Capco (Greenhouse `capco`, 117 India postings): a consulting firm owned by Wipro as far as Claude knows (not checked).

**Hire in India, no security role seen that day, not added (137; India postings in brackets):** Renesas (79, some "SoC" = system-on-chip jobs), UPS (209), Konecranes (68), U.S. Bank (55), Instawork (41), Halliburton (39), Fictiv (32), Zeta Global (32), athenahealth (31), Cohere Health (29), Wise (26), OpenGov (23), IKEA (23), Alfa Laval (23), Orion Innovation (21), Atlys (20), SurveyMonkey (20), Hitachi Solutions (20), United Airlines (18), Avathon (17), G2 (17), Truecaller (17), Quince (17), Third Bridge (17), ServiceTitan (17), Acceldata (15), Scopely (14), WTW (14), Endava (14), Endpoint Clinical (13), Zocdoc (12), Kobie (11), Parallel Wireless (11), Certa (10), Prodigal (9), DriveWealth (9), Resilinc (9), PDI Technologies (9), Skylo (9), Dunnhumby (9), Convera (8), Oportun (8), Bottomline Technologies (8), Zinier (8), Colgate-Palmolive (8), Zinnia (8), Aera Technology (7), Ivalua (7), BlueOptima (7), FloQast (7), EarnIn (6), Flexport (6), Assent (6), Conga (6), DISCO (6), Headout (6), SpotDraft (6), StarRez (6), Harvey (6), Nexla (6), Taboola (6), Crunchyroll (5), Skyflow (5), Turvo (5), Jitterbit (5), Black Duck (5), Perforce (5), FourKites (4), Hinge Health (4), MinIO (4), Mixpanel (4), Outreach (4), Xendit (4), Everbridge (4), IRIS Software (4), Jobber (4), Pattern (4), Project44 (4), Roku (4), Shipsy (4), StockX (4), YipitData (4), Cyara (4), Triomics (4), Articul8 (3), Globalization Partners (3), IonQ (3), Poshmark (3), Tamara (3), AppZen (3), JustAnswer (3), Karat (3), Megaport (3), Starburst (3), TrueFoundry (3), MasterControl (3), Singular (3), Greenlight (2), Oscilar (2), Quantcast (2), Spreetail (2), AnyDesk (2), Cambium Networks (2), EBANX (2), Genea (2), Ocrolus (2), Protegrity (2), Allica Bank (2), H1 (2), Portcast (2), StarTree (2), Xplor (2), Sitetracker (2), Bloomreach (1), Cin7 (1), Hootsuite (1), NoBroker (1), Paxos (1), PeopleGrove (1), Sardine (1), Skydio (1), Tazapay (1), Abbyy (1), Affinidi (1), EdgeConneX (1), NewtonX (1), Novo (1), Sensor Tower (1), Teikametrics (1), Turtlemint (1), Zapier (1), Encord (1), GoGuardian (1), Verto (1), Kenvue (1), Cloud Software Group (1), Sitecore (1).
Judged by job title.

**Readable, no India security role that day, not added (4):** Equinix (`careers.equinix.com`), Fidelity Investments (`jobs.fidelity.com/in/`), ADP
(`jobs.adp.com`), SMBC (`careerasia.smbc.co.jp`).

### 6.5 The PC finder's big run (550 names, 80 found, 2026-12-25)

Owner's list "Let's add lots of companies": Workday only, run on his PC. Judged by job title.

**Added (18), all Workday, scanned on the PC:**

| Company | Board | India postings | An India security role seen |
|---|---|---|---|
| IQVIA | `iqvia.wd1.myworkdayjobs.com/IQVIA` | 35 | Cybersecurity Analyst |
| Zoetis | `zoetis.wd5.myworkdayjobs.com/broadbean_external` | 4 | InfoSec L1 SOC Analyst |
| Edwards Lifesciences | `edwards.wd5.myworkdayjobs.com/EdwardsCareers` | 35 | Senior Analyst, Identity and Access Management |
| Solventum | `healthcare.wd1.myworkdayjobs.com/Search` | 76 | Vulnerability Management Engineer |
| Unisys | `unisys.wd5.myworkdayjobs.com/External` | 76 | Network Security Engineer |
| Rackspace | `rackspace.wd1.myworkdayjobs.com/External` | 18 | Security Analyst III |
| RIB Software | `aveva.wd3.myworkdayjobs.com/RIB_Careers` | 9 | Cybersecurity Operations Analyst |
| Zelis | `zelis.wd115.myworkdayjobs.com/ZelisCareers` | 21 | Sr. SOC Analyst |
| Guidehouse | `guidehouse.wd1.myworkdayjobs.com/External` | 166 | IT Cyber Security (India) T2 |
| Gartner | `gartner.wd5.myworkdayjobs.com/EXT` | 38 | Lead Security Engineer (PAM Implementation, ZSP, JIT) |
| Sandoz | `sandoz.wd103.myworkdayjobs.com/Sandoz_Careers` | 36 | IAM Security Architect |
| Blackbaud | `blackbaud.wd1.myworkdayjobs.com/ExternalCareers` | 55 | Senior Cyber Security Engineer - AppSec |
| Crowe | `crowe.wd12.myworkdayjobs.com/External_Careers` | 52 | Microsoft Security Engineering Manager |
| Diligent | `diligent.wd115.myworkdayjobs.com/Diligent_Careers` | 5 | Staff Security Operations Analyst |
| ResMed | `resmed.wd3.myworkdayjobs.com/ResMed_External_Careers` | 12 | Security Engineer - Cloud Security and AI |
| Diageo | `diageo.wd3.myworkdayjobs.com/Diageo_Careers` | 47 | PAM - Product Owner - Identity and Access Management |
| Ciena | `ciena.wd5.myworkdayjobs.com/Careers` | 11 | Insider Risk Specialist (Corporate Security) |
| Apollo Global Management | `athene.wd5.myworkdayjobs.com/Apollo_Careers` | 14 | Cyber MUM Associate |

Unisys, Rackspace, Guidehouse and Crowe are services or consulting firms, not Indian ones. The finder found RIB Software's board while looking for AVEVA, and Apollo's while
looking for Athene (part of Apollo). Gartner was held by ChatGPT's review earlier, reason not recorded.

**Already live (1):** "Hitachi Vantara" is the board of Hitachi. **Only guard jobs seen (1):** Jabil (123 India postings; not all results were read). **Unclear, not added (1):** Epiq ("Associate Cyber Review
Manager": reviews documents after data breaches). **Wrong board (1):** "Axis Bank" is AXIS Capital's.

**Hire in India, no security title that day, not added (58; India postings in brackets):** KBR (93), AspenTech (75), Zillow (53), KONE (50), Zebra Technologies (46), Regeneron (40), Levi Strauss (34), Regal Rexnord (33), Flowserve (31), Elanco (29), Flex (29), Sensata (27), Q2 (26), Valmet (25), WEX (24), Allegion (20), Sartorius (19), Eli Lilly (18), Experity (16), Pentair (15), Iron Mountain (11), Trintech (11), Kaleris (10), Circle (9), Cochlear (9), SEI (9), BorgWarner (8), Itron (8), Pitney Bowes (8), Kimberly-Clark (7), Evonik (7), Leidos (7), Envista (7), Moog (7), Convatec (5), Cognex (5), Stanley Black & Decker (5), Kantar (4), OutSystems (4), Cotality (4), Embecta (4), Forrester (3), Sun Life Global Solutions (2), CDK Global (2), CoStar Group (2), FMC (2), Terex (2), Woodward (2), AXIS Capital (2), Syniverse (2), Tapestry (1), Huntsman (1), Ryan Specialty (1), Digital Turbine (1), FTI Consulting (1), Parsons (1), Sedgwick (1), A-LIGN (the finder took it for Align Technology) (1).
AVEVA's own board had 37 India postings, none for security. For Allegion not all results were read.

**Not found on Workday under their name:** the other 470 names. 203 of them are listed elsewhere in this file or are live (First Citizens India, RELX for Elsevier and AHEAD, for example).
**The remaining ones (267):** ForgeRock, OneLogin, Veracode, BigID, LogRhythm, Red Canary, Mandiant, ZeroFox, SecurityScorecard, ESET, Malwarebytes, Avast, Symantec, Armis, Datto, Ansys, Humana, Walgreens, UOB, Checkout.com, Revolut, MobiKwik, BillDesk, Kraken, OKX, Crypto.com, Ripple, Chainalysis, Fireblocks, Cboe, Euronet, MoneyGram, Legal & General, Lincoln Financial, Unum, Progressive, Marks & Spencer, Puma, Ralph Lauren, Lyft, Gojek, Canva, Miro, Asana, Dropbox, Sonos, Air France KLM, Kellanova, British American Tobacco, Bunge, Air Liquide, Saint-Gobain, Fanuc, SoftBank, Ipsos, Majesco, Ebix, Mendix, Zycus, Archer, DataStax, PagerDuty, Tyk, OVHcloud, Jane Street, Man Group, Akuna Capital, Sumo Group, Games24x7, Snap, Pinterest, Reddit, Infinera, ExtraHop, Cofense, NetSPI, Onfido, Feedzai, Cellebrite, Nuix, Exterro, Relativity, Everlaw, Verimatrix, Irdeto, Synamedia, eMudhra, Semperis, LastPass, BlueCat, WatchGuard, Airties, iRobot, Lucid Motors, Aurora, TripAdvisor, Accor, Carnival, Royal Caribbean, BBC, Orsted, SolarEdge, First Solar, ReNew, Fluence, Swiss Post, Paylocity, Workhuman, Udemy, upGrad, Kioxia, SK hynix, Solidigm, Coty, Bupa, Zydus, Cipla, Biocon, Medpace, Elekta, Olympus, Terumo, Fresenius, B. Braun, Straumann, Sonova, Demant, IDEXX, Mettler Toledo, Bureau Veritas, Intertek, DNV, TUV, Aflac, Arrowhead, Autoliv, Avantor, BioMarin, Bread Financial, Bunzl, Celanese, Celestica, CGI, CHS, Clariant, Conduent, Corning, Covestro, Crane, CRH, CSL Behring, Dana Incorporated, Dentsply Sirona, Diebold Nixdorf, Eastman, Entegris, EPAM, Everest Group, First American, Freddie Mac, Genuine Parts, Hanesbrands, Harley-Davidson, Henkel, Henry Schein, Hershey, Hologic, Hubbell, Huntington Bank, IDEX, Incyte, Interpublic, IPG Photonics, ITT, Jack Henry, Jacobs, Janus Henderson, Kennametal, KeyBank, Knorr-Bremse, Kohler, L'Occitane, Lazard, Lincoln Electric, Lubrizol, LyondellBasell, M&T Bank, Mars, McCormick, Mondi, Mosaic, Nordea, NOV, Oshkosh, Owens Corning, Parker Hannifin, Perrigo, PPG, Quest Diagnostics, Ricoh, Selective Insurance, Sherwin-Williams, Signify, SITA, Smurfit Westrock, Staples, Syncron, Teleflex, Tenneco, Teva, Timken, TomTom, Transamerica, Under Armour, Univar, Valvoline, Vertafore, VF Corporation, Vishay, WESCO, Wyndham, Yara, Allegis, Ametek, APTARA, Aramark, Arcadis, Arch Capital, Assa Abloy, Bio-Rad, Brighthouse, Burns & McDonnell, Cadent, CNH Industrial, Computershare, ConocoPhillips, Cvent, Dematic, EBSCO, Equitable, Euroclear, First Abu Dhabi Bank, Foundever, Gates, Genworth, GHD, Inchcape, Lennox, Lionbridge, Mercer, Mondee, Nutrien, Penske, Pitchbook, Planview, RealPage, Ryanair, SitusAMC, Slalom, Spirent, Stantec, StoneX, Telus, Truist, Veritiv, Western Alliance, WSP.
Claude also tried them on Greenhouse, Lever, Ashby and SmartRecruiters. They may use a job system neither can search; whether they hire for security in India is not known.

### 6.6 More job sites found by web search (2026-12-25, owner: "Keep going")

Read live by Claude with the bot's own readers.

| Added (8) | Job system | An India security role seen |
|---|---|---|
| Dassault Systemes | sitemap `www.3ds.com` | Cyber Security Engineer, Pune (its text asks for 2-5 years) |
| Kroll | sitemap `careers.kroll.com` | Associate, Threat Intelligence |
| Vertiv | Oracle `egup.fa.us2.oraclecloud.com` | Application and Product Security II Engineer II |
| Fujitsu | SuccessFactors `www.jobs.global.fujitsu.com` | Vulnerability Management Expert |
| Societe Generale | sitemap `careers.societegenerale.com` | Cyber Security Senior Analyst |
| TTEC | sitemap `www.ttecjobs.com` | Cloud Security Specialist |
| McDonald's | SuccessFactors `jobs.mcdonalds.com` | Security Analyst, Incident Response - GSOC |
| Thermo Fisher Scientific | Phenom `jobs.thermofisher.com` | Staff Engineer / Product Security & DevSecOps |

Fujitsu, Kroll and TTEC are services companies, not Indian ones.

**Readable, no India security role that day, not added (7; India postings the bot saw in brackets):** BASF (13), Syngene (10), Ness (5), ADB Safegate (3), Saama (3), Volkswagen Group (1),
Mercedes-Benz (1). lululemon, Xerox and Deutsche Boerse showed no India job (section 5).

### 6.7 Found by searching the job systems for India security jobs (2026-12-26, owner: "let's now start working on adding more companies")

Instead of trying names, web searches looked for security jobs in India on Lever, Greenhouse, Ashby, SmartRecruiters, Jobvite, Workday, Oracle, Eightfold, Avature.
Each board was then read live by Claude with the bot's own readers.

| Added (24) | Job system | An India security role seen |
|---|---|---|
| UltraViolet Cyber | Lever `uvcyber` | Security Analyst (2-4 years, or an internship or education in the field), Bengaluru |
| Smiths Group | SmartRecruiters `SmithsGroup2` | Cybersecurity Analyst, Pune |
| qlub | Ashby `qlub` | Cybersecurity Engineer |
| Beghou Consulting | Lever `beghouconsulting` | IT Security Engineer |
| Talkdesk | Greenhouse `talkdesk2` | Customer Trust Analyst (Information Security) |
| Cordance | Greenhouse `cordance` | Infrastructure Security Engineer- VM & Remediation |
| Skild AI | Greenhouse `skildai-careers` | Security Engineer |
| Clearwater Security | Greenhouse `clearwater` | Junior SOC 2 Type 2 Auditor; Junior Consultant - Vulnerability Assessment |
| Merck KGaA | Phenom `careers.emdgroup.com` | Cyber Security Expert |
| UKG | Eightfold `apply.ukg.com` | Staff Information Security Engineer |
| DTCC | Oracle `ebxr.fa.us2.oraclecloud.com` | Senior IAM Engineer |
| Nielsen | SmartRecruiters `TheNielsenCompany` | Senior Cyber Operations Analyst I |
| Intuitive Surgical | SmartRecruiters `Intuitive` | IT Security Analyst - RBAC |
| Sopra Steria | SmartRecruiters `SopraSteria1` | Cyber Security Analyst (Mitre Att&ck) |
| Truveta | Greenhouse `truveta` | Security Engineer - Cloud Infrastructure |
| Juniper Square | Ashby `junipersquare` | Principal Security Engineer, Detection & Response |
| Ema | Ashby `ema` | Senior Security Engineer - Cloud & AI Platform |
| Ambient.ai | Ashby `ambient.ai` | Senior Security Engineer |
| Onit | Lever `onit` | Principal Data & AI Security Engineer |
| AHEAD | Lever `thinkahead` | Senior Technical Consultant, Security |
| EY | SuccessFactors `careers.ey.com` | Analyst - Tech Consulting - Cyber Security (0-3 years), Noida |
| Deloitte (two sites) | Avature `usijobs.deloitte.com` (US-India offices), SuccessFactors `southasiacareers.deloitte.com` | Specialist - Security Infrastructure Monitoring Analyst |
| KPMG Global Services | Oracle `ejgk.fa.em2.oraclecloud.com` | Cyber Strategy & Risk - Associate Consultant |
| Capgemini | SuccessFactors `careers.capgemini.com` | SAP GRC Security |

EY, Deloitte, KPMG and Capgemini: owner, 2026-12-26 ("Add consulting firms", asked about these four by name; Accenture and Capco stay out).
UltraViolet Cyber, Clearwater Security, AHEAD, Sopra Steria and Beghou are services or consulting firms, not Indian ones as far as Claude knows. Clearwater was turned down in an
early finder batch as "pentest/SOC-2 auditor jobs"; it fits the owner's rule of 2026-12-25.

**Read, no India security role that day (11; India postings the bot saw in brackets):** T-Systems (53), OpenFX (18), ACI Worldwide (14), CertifyOS (12), Litmos (9), Blenheim Chalcot India (6), CSC (4), Cyncly (3), Rearc (2), The Economist Group (2), Nexus One (1). Huawei's board has security jobs, but they are from 2017.

**Read, no India job (7):** Keyloop, Degreed, SentiLink, Fivesky, AssetWatch, Machinify, Ollion.

**Unclear, not added (1):** Brillio (148 India postings, two in security): an IT-services firm; whether it counts as Indian is for the owner.

### 6.8 The PC finder's fourth run (35 exact Workday boards, 2026-12-26)

Boards taken from real job links found by web search. Judged by job title.

| Added (18) | Board | India postings | An India security role seen |
|---|---|---|---|
| Fresenius Medical Care | `freseniusmedicalcare.wd3.myworkdayjobs.com/fme` | 61 | Associate Analyst - Cyber Defence Center |
| Optiv | `optiv.wd5.myworkdayjobs.com/Optiv_Careers` | 13 | Principal Analyst - SOC, Bangalore |
| Teleperformance | `onetp.wd1.myworkdayjobs.com/Teleperformance` | 1242 | Information Security Analyst I |
| CorroHealth | `corrohealth.wd1.myworkdayjobs.com/CorroHealthIndia` | 162 | Sr Analyst - SOC |
| Owens & Minor | `owensminor.wd1.myworkdayjobs.com/OMCareers` | 22 | Junior SOC Analyst-1 |
| News Corp (Dow Jones) | `dowjones.wd1.myworkdayjobs.com/News_Corp_Careers` | 11 | Associate Engineer, Defensive Security Operations |
| Revantage | `revantage.wd1.myworkdayjobs.com/Revantage` | 117 | Associate, Information Security Analyst |
| CSG | `csgi.wd5.myworkdayjobs.com/csgcareers` | 28 | Information Security Analyst II |
| Ensono | `itoinc.wd1.myworkdayjobs.com/EnsonoIN` | 84 | Associate Security Analyst |
| Comscore | `comscore.wd5.myworkdayjobs.com/External` | 13 | Security Operations Analyst |
| Aliaxis (Ashirvad) | `aliaxis.wd3.myworkdayjobs.com/Aliaxis_IndiaAshirvad1` | 37 | Cyber Security Analyst |
| Arete | `areteir.wd1.myworkdayjobs.com/Arete-Careers` | 12 | Senior Security Analyst-GSOC |
| Barry-Wehmiller | `barrywehmiller.wd1.myworkdayjobs.com/BWCareers` | 31 | Network Security Engineer |
| Omnissa | `omnissa.wd501.myworkdayjobs.com/omnissa_external_career_site` | 4 | Senior Information Security Analyst (Infosec) |
| Procore | `procore.wd12.myworkdayjobs.com/Procore_External_Careers` | 9 | Senior Security Engineer |
| Evolent | `evolent.wd1.myworkdayjobs.com/External` | 15 | IAM Analyst - Privileged Access |
| NTT Global Data Centers | `nttglobaldatacenters.wd501.myworkdayjobs.com/External` | 60 | Senior Associate Network & Security Engineer |
| Sagility | `sagility.wd1.myworkdayjobs.com/Sagility_Careers_IND` | 105 | AVP - Application Security |

Optiv, Teleperformance, CorroHealth, Ensono and Arete are services companies, not Indian ones as far as Claude knows. Sagility (health-insurance back-office work) may count as Indian:
added because the owner said so when asked ("Add Sagility").

**No security title in India that day, not added (4; India postings seen by the finder):** dentsu (115), Concentrix (87), Avnet (18), Everise (13).
Read again, still no security title (at Allegion not all results were read): Allegion, AVEVA, CDK Global, Itron, Levi Strauss, Syniverse (6.5). Nothing from Kyndryl's board (section 1), nor from the five in section 5.
