# Running Job Sentinel on your PC (Workday + sites that block GitHub)

Workday blocks GitHub's servers, so all Workday companies (and any company marked
`runner: pc` in config/companies.yaml) are scanned from Prashant's PC once a day.
GitHub's scheduled runs skip them. Each PC run covers jobs posted from the day before the
previous PC run (a skipped day is caught up; never more than 14 days back). The very first PC run
looked back only 1 day (`pc_cutoff` in src/main.py), so older jobs that were already open were never
sent (ISSUES_LOG.md #35).

## One-time setup (Command Prompt)
1. Update Git:            `winget upgrade --id Git.Git -e`
   (if winget isn't available: `git update-git-for-windows`)
2. Get the repo:          `git clone https://github.com/Prashantsingh02/job-sentinel.git "X:\job sentinal\repo"`
3. Secrets file: open Notepad, type these two lines with YOUR values, save as
   `X:\job-sentinel-private\job-sentinel-secrets.txt` (also accepted: the folder that contains the
   repo, or your Windows user folder). Never inside the repo folder (public repo), and preferably not in
   a folder connected to an AI tool. Never commit or paste it anywhere:
   ```
   TELEGRAM_BOT_TOKEN=...
   TELEGRAM_CHAT_ID=...
   ```
4. The first run that saves to GitHub opens a browser to sign in to GitHub once (Git Credential Manager).

## Daily
Double-click `X:\job sentinal\repo\scripts\pc\run_on_pc.bat`.
Avoid starting it around 10:00 / 14:00 / 18:00 / 22:00 IST (GitHub's runs): two runs saving at
the same moment can make one forget what the other sent, which may repeat a few alerts once.

## Testing new PC companies
Double-click `validate_on_pc.bat` and paste the output to Claude.

## audit_on_pc.bat
Shows why Workday companies show 0 postings: all jobs, India jobs, security results, and where each was dropped.
Double-click it; it writes audit_results.md (kept on your PC only). Tell Claude "audit done".
