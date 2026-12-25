# Dropped companies

Every company taken off the bot's candidate list, plus the companies looked at and never added. The owner asked
for this on 2026-12-23: "we should keep a track of all the companies that we have dropped so far".

**Add a line here in the same PR as every future drop.** Section 4 lists the 140 companies from the 169-company check.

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
