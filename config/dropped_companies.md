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

**The owner has not dropped any of these.** They were looked at by Claude; most have no India job right now.
Checked in the last week of December, a quiet time for hiring: **check again in mid-January 2027** (suggested by Claude).

How they were checked on 2026-12-25: the company's own public job list was read on Greenhouse, Ashby, Lever or
SmartRecruiters where one was found, and run through the bot's rules. "Job list not found" means only a web search was
done, so an India job could have been missed. Board names were tried by name and checked by eye. Glassdoor was not checked.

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
| Cathedral | web search only | US government or military work; no India job |

### 4.4 Has India jobs, but none passes the rules (10)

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

### 4.5 Job list read, no India job on it (70)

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

### 4.6 Job list not found, web search only (49)

| Company | What the web search showed (no India security job at any of them) |
|---|---|
| SpaceXSI | one posting names India as an office country; field and deployment roles only |
| CapCut | parent ByteDance hires in Gurugram, no CapCut or security job seen |
| Paper | no India job found |
| Manus | Singapore and Tokyo |
| Base44 | Tel Aviv, New York, London |
| DeepSeek | China |
| DataForSEO | search returned nothing useful |
| Neon | Databricks (live) announced buying it in May 2025. The boards named "neon" are other companies |
| Browserbase | search returned nothing useful |
| HeyReach | search returned nothing useful |
| Windsor.ai | Serbia and Malaysia |
| Metricool | Spain |
| SMTP2GO | no India job found |
| Daytona | San Francisco, New York, Croatia |
| Conductor | San Francisco |
| Mobbin | remote near UTC+8, India not confirmed |
| Screen Studio | no India job found |
| Instantly | remote, countries not stated |
| Aikido | India sales and customer success jobs |
| Cal.com | remote, India not confirmed |
| DeepInfra | EU |
| Kling AI | no India job found |
| OptiSigns | Vietnam and US |
| Sendblue | US |
| Upstash | remote anywhere, no security job seen |
| WeTransfer | Europe (Bending Spoons) |
| Scrape.do | search returned nothing useful |
| Superwhisper | remote or Toronto |
| Method Security | New York and Washington. The boards named "method" are other companies |
| Corma | French |
| Sentra | New York and Tel Aviv. The board named "sentra" is another company |
| Onyx Security | Israel and US. The board named "onyx" is another company |
| Blackwall | Europe |
| XBOW | US and Europe; offensive security |
| Dream | Tel Aviv, Vienna, Abu Dhabi |
| Oligo | no India job found |
| Oasis Security | Tel Aviv and US. The board named "oasis" is another company |
| Zenity | no India job found |
| Vega | Tel Aviv and New York. The board named "vega" is another company |
| Straiker | office in Bengaluru, no job seen |
| Cyera | offices in New York, Tel Aviv, London |
| Alice | Israel, US, Poland, Philippines, UK |
| ThreatLocker | no India job found |
| Neo | Boston and Tel Aviv |
| Spur Intelligence | US and UK remote. The board named "spur" is another company |
| Ent | San Francisco, no openings seen |
| LeapXpert | no India job found |
| Kai | US and UK |
| Claroty | Product Support Engineer, remote India |
