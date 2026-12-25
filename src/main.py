"""Job Sentinel orchestrator.

Run: python -m src.main [--dry-run] [--profile NAME]

Production properties:
- Per-company isolation: one broken company/slug can NEVER kill the run;
  it's logged and reported in the run summary instead.
- Bounded parallelism (ThreadPool) — the run finishes in minutes, not an hour.
- At-least-once delivery: jobs are marked "seen" ONLY after notification
  succeeds, so a Telegram outage means a retry next run, never a lost job.
- Non-zero exit only on systemic failure (>50% companies failed), so GitHub
  Actions alerts you when something is truly broken, not on one flaky API.
"""
from __future__ import annotations

import argparse
import json
import zlib
import logging
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import yaml

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from . import dedupe, digest, enrich, health
from .adapters import LISTED, PartialScanError, fetch_jobs, listed_count
from .dates import absolute_posted, parse_posted, relative_posted
from .matcher import MatchConfig, Matcher, needs_detail
from .models import Company, Job
from .notifier import notify
from .state import SeenStore
from .tracker import update_tracker

ROOT = Path(__file__).resolve().parent.parent
STATE_FILE = ROOT / "state" / "seen_jobs.json"
WORKDAY_REPOST_DAYS = 2   # relative-date repost: posting date at least this many days after first seen
TRACKER_FILE = ROOT / "tracker.xlsx"
SENT_LOG = ROOT / "state" / "sent_log.jsonl"      # jobs sent per day, for the daily digest
HEALTH_FILE = ROOT / "state" / "health.json"      # per-company health across runs
DIGEST_HOUR_IST = 22                              # the 22:00 IST run sends the daily digest
DIGEST_WINDOW_MIN = 180                           # 22:00–00:59 IST: tolerates late GitHub starts
DIGEST_MARK = ROOT / "state" / "last_digest.txt"  # IST date of the last digest sent (once per day)
MAX_WORKERS = 6
PC_WORKERS = 8        # PC run: Workday sites side by side (each site keeps its own gap)
FRESH_DAYS = 14   # see shared/RESEARCH_scanning.md §4
PC_MARK = ROOT / "state" / "last_pc_run.txt"   # UTC time of the last completed run on Prashant's PC


def pc_cutoff(now: datetime, mark_text: str):
    """Oldest posting date a PC run alerts on: the day before the last PC run (Workday dates are
    whole days: "Posted Yesterday"), so a skipped day is still covered. First run: yesterday.
    Never older than FRESH_DAYS."""
    today = now.date()
    try:
        last = datetime.fromisoformat(mark_text.strip()).date()
    except ValueError:
        last = today
    cutoff = last - timedelta(days=1)
    return max(cutoff, today - timedelta(days=FRESH_DAYS))


def first_look_file():
    """state/pc_first_look.json: PC companies whose last FRESH_DAYS days have been covered once."""
    return PC_MARK.with_name("pc_first_look.json")


def load_first_look() -> set[str]:
    """Missing or unreadable file = no company covered yet: they are looked at again, and jobs already
    sent stay remembered in seen_jobs.json."""
    try:
        names = json.loads(first_look_file().read_text("utf-8"))["companies"]
        return {str(n) for n in names} if isinstance(names, list) else set()
    except (OSError, ValueError, KeyError, TypeError):
        return set()


def should_advance_pc_mark(undelivered: list, deferred: list) -> bool:
    """Move the PC run's 'last run' date forward only when every alertable job went out.
    If jobs were held back by the per-run cap or failed to send, keep the old date, so
    the next PC run's date cutoff still covers them (otherwise a job held back twice
    fell before the cutoff and was remembered silently, never sent)."""
    return not undelivered and not deferred


IST = ZoneInfo("Asia/Kolkata")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("main")


def _posting_date(j: Job):
    """The job's real posting date for the re-alert rule, or None (relative or "last changed" date)."""
    return absolute_posted(j.posted_at) if j.date_is_posting else None


def _remember_date(j: Job):
    """Date stored with a job when it is marked: its real posting date, else a day-exact relative date
    (Workday "Posted Today / N Days Ago"). Stored as posted:<id>, which merges by the LATEST date, so a
    PC/GitHub state merge can't bring back an older date and re-alert the same repost (review 2026-12-22)."""
    return _posting_date(j) or (relative_posted(j.posted_at, datetime.now(timezone.utc).date())
                                if j.date_is_posting else None)


def load_companies() -> list[Company]:
    raw = yaml.safe_load((ROOT / "config" / "companies.yaml").read_text("utf-8"))
    out = []
    for c in raw.get("companies", []):
        comp = Company(
            name=c["name"], ats=c["ats"], slug=c["slug"],
            workday_host=c.get("workday_host"), workday_path=c.get("workday_path"), workday_tenant=c.get("workday_tenant"),
            sitemap_url=c.get("sitemap_url"), job_data_url=c.get("job_data_url"), job_url_pattern=c.get("job_url_pattern"), job_text_pattern=c.get("job_text_pattern"), country=c.get("country"), runner=c.get("runner"), oracle_host=c.get("oracle_host"), oracle_site=c.get("oracle_site"), oracle_location_id=c.get("oracle_location_id"), avature_url=c.get("avature_url"), eightfold_host=c.get("eightfold_host"), eightfold_domain=c.get("eightfold_domain"), sf_url=c.get("sf_url"), sf_feed_locale=c.get("sf_feed_locale"), sf_json_locale=c.get("sf_json_locale"), sf_location_search=c.get("sf_location_search", True), jibe_host=c.get("jibe_host"), jibe_job_path=c.get("jibe_job_path"), phenom=c.get("phenom"), spire2grow=c.get("spire2grow"),
            enabled=c.get("enabled", True),
        )
        if comp.enabled:
            out.append(comp)
    return out


def load_settings(profile_override: str | None) -> tuple[MatchConfig, int]:
    raw = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text("utf-8"))
    profile_name = profile_override or raw["active_profile"]
    prof = raw["profiles"][profile_name]
    kwargs = {}
    if "exclude_companies" in prof:
        kwargs["exclude_companies"] = prof["exclude_companies"] or []
    if "exclude_title_patterns" in prof:
        kwargs["exclude_title_patterns"] = prof["exclude_title_patterns"] or []
    cfg = MatchConfig(
        keywords=prof.get("keywords") or [],
        product_keywords=prof.get("product_keywords") or [],
        title_keywords=prof.get("title_keywords") or [],
        max_experience_years=int(prof.get("max_experience_years", 3)),
        **kwargs,
    )
    cap = int((raw.get("report") or {}).get("max_jobs_per_run", 60))
    log.info("Profile: %s | %d keywords + %d product codes | ≤%d yrs experience | excluded companies: %s",
             profile_name, len(cfg.keywords), len(cfg.product_keywords),
             cfg.max_experience_years, ", ".join(cfg.exclude_companies) or "none")
    return cfg, cap


WORKDAY_SLOTS = 4   # 4 scheduled runs a day -> every Workday company is scanned once a day


def workday_slot(name: str) -> int:
    return zlib.crc32(name.strip().lower().encode("utf-8")) % WORKDAY_SLOTS


def run_slot(now_utc: datetime) -> int:
    """Scheduled runs at 04:30/08:30/12:30/16:30 UTC map to slots 1/2/3/0 — all four covered daily."""
    return (now_utc.hour // 4) % WORKDAY_SLOTS


def workday_rotation(companies: list[Company], now_utc: datetime, scan_all: bool = False) -> list[Company]:
    """Workday rate-limits GitHub's servers hard (validate run 2026-12-08: 429 on almost every
    Workday company). So each Workday company is scanned in ONE of the 4 daily runs; all other
    job sites are scanned every run. Seed / --all-workday scan everything."""
    if scan_all:
        return companies
    slot = run_slot(now_utc)
    keep = [c for c in companies if c.ats != "workday" or workday_slot(c.name) == slot]
    skipped = [c.name for c in companies if c not in keep]
    if skipped:
        log.info("Workday rotation: slot %d this run; %d Workday companies wait for their slot: %s",
                 slot, len(skipped), ", ".join(skipped))
    return keep


def _with_details(matched: list[Job], matcher: Matcher) -> list[Job]:
    """Jobs that passed only because their text was too short: open the job page, judge again.
    A senior-sounding title that still states no experience is KEPT and tagged
    "senior-sounding title — verify" (owner, 2026-12-10)."""
    keep, opened = [], 0
    for j in matched:
        if needs_detail(j) and opened < enrich.MAX_PER_COMPANY:
            opened += 1
            if enrich.add_detail(j) and not matcher.evaluate(j):
                log.info("%s | %s: dropped after reading the job page (%s)", j.company, j.title,
                         j.experience_note)
                continue
        keep.append(j)
    return keep


def scan_company(company: Company, matcher: Matcher) -> tuple[str, list[Job], str, int]:
    """Returns (company, matched_jobs, error, postings_fetched). Never raises."""
    try:
        LISTED.pop(company.name, None)
        error = ""
        try:
            jobs = fetch_jobs(company)
        except PartialScanError as exc:
            jobs, error = exc.jobs, str(exc)
            log.error("%-22s FAILED (partial results retained): %s", company.name, error)
        matched = [j for j in jobs if j.title and j.url and matcher.evaluate(j)]
        matched = _with_details(matched, matcher)
        log.info("%-22s %4d postings → %d matches", company.name, len(jobs), len(matched))
        return company.name, matched, error, listed_count(company, len(jobs))
    except Exception as e:  # noqa: BLE001 — isolation by design
        log.error("%-22s FAILED: %s", company.name, e)
        return company.name, [], str(e) or type(e).__name__, 0


def _digest_day(now: datetime):
    """The IST day a digest covers: after midnight (late run), it's still yesterday's digest."""
    ist = now.astimezone(IST)
    return ist.date() if ist.hour >= DIGEST_HOUR_IST else ist.date() - timedelta(days=1)


def _send_daily_digest(now: datetime) -> None:
    from .notifier import send_telegram_excel
    day = _digest_day(now)
    try:
        last = DIGEST_MARK.read_text("utf-8").strip() if DIGEST_MARK.exists() else ""
    except OSError:
        last = ""
    if last == day.isoformat():
        log.info("Daily digest for %s already sent; skipping.", day)
        return
    tmp = ROOT / "state" / f"daily_digest_{day.isoformat()}.xlsx"
    try:
        records = digest.load_day(SENT_LOG, day)
        silent = health.report_rows(health.load_state(HEALTH_FILE))
        digest.build_digest_workbook(records, tmp, day, company_health=silent)
        note = f"; {len(silent)} compan{'y' if len(silent) == 1 else 'ies'} found no jobs or failed (sheet 2)" \
            if silent else ""
        if not send_telegram_excel(str(tmp), f"📋 Daily digest {day.isoformat()}: "
                                             f"{len(records)} job(s) sent that day, remote first{note}"):
            log.error("Daily digest upload failed; will retry on the next run inside the window.")
            return
        DIGEST_MARK.parent.mkdir(parents=True, exist_ok=True)
        DIGEST_MARK.write_text(day.isoformat() + "\n", "utf-8")
        removed = digest.prune_log(SENT_LOG, day, keep_days=30)
        log.info("Daily digest sent (%d jobs); pruned %d old log line(s).", len(records), removed)
    except Exception as e:  # noqa: BLE001 — never fatal
        log.error("Daily digest failed: %s", e)
    finally:
        tmp.unlink(missing_ok=True)   # lives in Telegram, not the repo


def _health_check(results: dict[str, tuple[int, str]], names: list[str], now: datetime) -> None:
    from .notifier import send_telegram_text
    try:
        state = health.load_state(HEALTH_FILE)
        health.record_run(state, results, names, now)
        today_ist = now.astimezone(IST).date()
        due = health.due_for_alert(state, health.problems(state), today_ist)
        msg = health.format_health_message(due)
        if msg and send_telegram_text(msg):
            health.mark_alerted(state, due, today_ist)
        health.save_state(HEALTH_FILE, state)
    except Exception as e:  # noqa: BLE001 — never fatal
        log.error("Health check failed: %s", e)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="Print matches, no notify, no state write")
    ap.add_argument("--profile", default=None, help="Override active_profile from settings.yaml")
    ap.add_argument("--all-workday", action="store_true",
                    help="Scan every Workday company this run (normally each is scanned in 1 of 4 daily runs).")
    ap.add_argument("--where", choices=["github", "pc"], default="github",
                    help="github = companies GitHub can reach (default); pc = Workday + others that block GitHub, "
                         "run on Prashant's PC (scripts/pc/run_on_pc.bat)")
    ap.add_argument("--seed", action="store_true",
                    help="Mark every currently-matching job as seen WITHOUT sending anything. "
                         "Use once when going live on a new repo or after changing the job-ID scheme.")
    args = ap.parse_args()

    configured = load_companies()
    mine = [c for c in configured if c.where == args.where]
    log.info("Run on %s: %d of %d companies (the rest run on %s).", args.where, len(mine), len(configured),
             "the PC" if args.where == "github" else "GitHub")
    scan_started = datetime.now(timezone.utc)
    if args.where == "pc":
        from .adapters import workday as _wd
        _wd.configure_for_pc()
        mark = PC_MARK.read_text("utf-8") if PC_MARK.exists() else ""
        _wd.POSTED_SINCE = pc_cutoff(scan_started, mark)   # don't open postings that can't be sent
        # First look (owner, 2026-12-25): a company not covered yet gets the last FRESH_DAYS days once, like
        # on GitHub. The normal window starts the day before the last run, so its older open jobs were never sent.
        looked = load_first_look() & {c.name for c in mine}
        first_look = {c.name for c in mine} - looked
        wide = scan_started.date() - timedelta(days=FRESH_DAYS)
        _wd.POSTED_SINCE_FOR = {name: wide for name in first_look}
        if first_look:
            log.info("First look: last %d days for %d companies.", FRESH_DAYS, len(first_look))
        companies = mine                                  # once a day, everything
    else:
        companies = workday_rotation(mine, datetime.now(timezone.utc), scan_all=args.seed or args.all_workday)
    match_cfg, cap = load_settings(args.profile)
    matcher = Matcher(match_cfg)
    store = SeenStore(STATE_FILE)

    all_matches: list[Job] = []
    failures: dict[str, str] = {}
    health_results: dict[str, tuple[int, str]] = {}
    with ThreadPoolExecutor(max_workers=PC_WORKERS if args.where == "pc" else MAX_WORKERS) as pool:
        futs = [pool.submit(scan_company, c, matcher) for c in companies]
        for fut in as_completed(futs):
            name, matched, err, fetched = fut.result()
            health_results[name] = (fetched, err)
            if err:
                failures[name] = err
            all_matches.extend(matched)

    # Dedup within the run (same job can surface via multiple Workday searches / offices)
    uniq: dict[str, Job] = {}
    for j in all_matches:
        uniq.setdefault(j.fingerprint, j)

    unseen = [j for j in uniq.values() if store.is_new(j.fingerprint)]
    # Re-alert a seen job whose posting date is now later (same-ID repost; owner, 2026-12-22).
    # Only real calendar dates count (absolute_posted); a seen job with no date on record yet
    # just gets its date remembered, so the first run after this change sends no flood.
    # A "last changed" date (Greenhouse updated_at, sitemap <lastmod>) never counts: date_is_posting.
    run_day = datetime.now(timezone.utc).date()   # same clock as the freshness step below
    reposted = []
    for j in uniq.values():
        if store.is_new(j.fingerprint):
            continue
        d = _posting_date(j)
        if d is None:
            # Relative date (Workday "Posted Today / N Days Ago"; owner chose option A, 2026-12-22):
            # re-alert when it is at least WORKDAY_REPOST_DAYS later than the day the job was first
            # seen (the margin absorbs a one-day timezone shift). Normal ageing keeps the same date.
            r = relative_posted(j.posted_at, run_day) if j.date_is_posting else None
            known = [x for x in (store.posted(j.fingerprint), store.first_seen(j.fingerprint)) if x]
            base = max(known) if known else None    # the LATER of the stored date and first seen
            if r is not None and base is not None and r >= base + timedelta(days=WORKDAY_REPOST_DAYS):
                reposted.append(j)
        elif store.reposted(j.fingerprint, d):
            reposted.append(j)
        elif store.posted(j.fingerprint) is None and not args.dry_run:
            store.note_posted(j.fingerprint, d)
    # Jobs whose only date is a "last changed" date (sitemap <lastmod>, Greenhouse updated_at) are
    # remembered while they are still listed, so the 30-day memory can't make them look new and
    # an edit can't make them look fresh (owner, 2026-12-22). Forgotten 30 days after last listed.
    if not args.dry_run:
        for j in uniq.values():
            # only a real "last changed" date; jobs with no date at all are sent again (owner)
            if not j.date_is_posting and (j.posted_at or "").strip() and not store.is_new(j.fingerprint):
                store.touch(j.fingerprint)
    if reposted:
        log.info("Re-alert: %d seen job(s) have a new posting date.", len(reposted))
    unseen += reposted
    if args.seed:
        for j in unseen:
            store.mark(j.fingerprint, _remember_date(j))
        store.save()
        log.info("SEED: marked %d matching job(s) as seen; nothing sent. Alerts start next run.", len(unseen))
        return 0

    # Freshness rule (shared/RESEARCH_scanning.md §4): an unseen job whose posting
    # date is KNOWN and older than FRESH_DAYS is remembered silently, not alerted.
    # Unknown dates are alerted (never lose a job because a site has no date).
    today = datetime.now(timezone.utc).date()
    oldest_ok = today - timedelta(days=FRESH_DAYS)
    if args.where == "pc":   # PC run: only jobs posted since the last PC run (Prashant, 2026-12-08)
        mark = PC_MARK.read_text("utf-8") if PC_MARK.exists() else ""
        oldest_ok = pc_cutoff(scan_started, mark)
    oldest_for = {name: wide for name in first_look} if args.where == "pc" else {}
    new_jobs, stale = [], []
    for j in unseen:
        posted = parse_posted(j.posted_at, today)
        (stale if posted is not None and posted < oldest_for.get(j.company, oldest_ok) else new_jobs).append(j)
    if stale:
        log.info("Freshness: %d unseen job(s) posted before the window (%s) remembered without alert.", len(stale), oldest_ok)
        if not args.dry_run:
            for j in stale:
                store.mark(j.fingerprint, _remember_date(j))
    # Same role re-posted under a new id, or once per city: send it once (src/dedupe.py).
    # Runs AFTER the freshness rule, so every copy is judged on its own date: a fresh copy in a
    # new city is never swallowed by an old copy of the same role (review 2026-12-10).
    new_jobs, repeats, city_copies = dedupe.collapse(
        new_jobs, dedupe.recently_sent(SENT_LOG, datetime.now(timezone.utc).astimezone(IST).date()))
    if repeats and not args.dry_run:
        for j in repeats:
            store.mark(j.fingerprint, _remember_date(j))

    def mark_city_copies(kept: list[Job]) -> None:
        """Copies in other cities are remembered only with the alert that lists their city."""
        for k in kept:
            for c in city_copies.get(k.fingerprint, []):
                store.mark(c.fingerprint, _remember_date(c))

    # Jobs within 2 days of the freshness limit go first, so the per-run cap can never
    # defer them until they turn "stale" and get dropped silently (Gemini REVIEW-002 #5).
    def _near_stale(j: Job) -> bool:
        # A merged alert counts as near-stale if ANY of its city copies is: otherwise a copy
        # could turn stale while the alert waits under the cap, and its city would be lost.
        for x in [j, *city_copies.get(j.fingerprint, [])]:
            p = parse_posted(x.posted_at, today)
            if p is not None and (today - p).days >= FRESH_DAYS - 2:
                return True
        return False
    new_jobs.sort(key=lambda j: (not _near_stale(j), -j.score, j.company, j.title))
    if len(new_jobs) > cap:
        log.warning("Capping notification at %d of %d new jobs (rest go out next run).", cap, len(new_jobs))
        deferred, new_jobs = new_jobs[cap:], new_jobs[:cap]
    else:
        deferred = []

    log.info("Companies: %d ok / %d failed | matches: %d | NEW: %d",
             len(companies) - len(failures), len(failures), len(uniq), len(new_jobs))

    if args.dry_run:
        for j in new_jobs:
            print(f"[{j.score:>2}] {j.company} | {j.title} | {j.location} ({j.location_note}) | "
                  f"{j.experience_note} | {','.join(j.matched_keywords)} | {j.url}")
        return 0

    now = datetime.now(timezone.utc)
    undelivered: list[Job] = []
    if new_jobs:
        result = notify(new_jobs)          # instant text alerts with links
        # notify() returns the delivered jobs (a bool from older code/mocks: all or nothing).
        if isinstance(result, bool):
            got = list(new_jobs) if result else []
        else:
            got = list(result)
        undelivered = [j for j in new_jobs if not any(j is g for g in got)]
        if got and undelivered:
            log.error("%d of %d job(s) not delivered; they stay unmarked and retry next run.",
                      len(undelivered), len(new_jobs))
        new_jobs = got
        delivered = bool(got)
    else:
        delivered = False
        log.info("No new jobs this run.")

    if new_jobs and delivered:
        # 1) Remember them FIRST and save immediately, so a later crash/timeout can't cause repeats.
        for j in new_jobs:
            store.mark(j.fingerprint, _remember_date(j))
        mark_city_copies(new_jobs)
        store.save()
        try:  # daily log for the end-of-day digest
            digest.record_sent(SENT_LOG, new_jobs, now)
        except Exception as e:  # noqa: BLE001 — digest is a bonus, never blocks alerts
            log.error("Recording sent jobs for the digest failed: %s", e)
        try:  # cumulative archive of SENT jobs only
            added = update_tracker(TRACKER_FILE, new_jobs)
            log.info("Archive tracker: %d row(s) added.", added)
        except Exception as e:  # noqa: BLE001 — never blocks alerts
            log.error("Archive tracker update failed: %s", e)
        # 2) Compiled Excel of THIS run's jobs → sent as a file into Telegram
        from .notifier import send_telegram_excel
        from .tracker import build_run_workbook
        # Runner clock is UTC; the caption says IST, so convert (old code labelled UTC time as IST).
        stamp = datetime.now(timezone.utc).astimezone(IST).strftime("%Y-%m-%d_%H%M")
        run_xlsx = ROOT / "state" / f"new_jobs_{stamp}.xlsx"
        try:
            build_run_workbook(run_xlsx, new_jobs)
            send_telegram_excel(
                str(run_xlsx),
                f"📊 {len(new_jobs)} new cybersecurity jobs — {stamp.replace('_', ' ')} IST run",
            )
        except Exception as e:  # noqa: BLE001 — Excel is a bonus, never blocks alerts
            log.error("Run-Excel build/send failed: %s", e)
        finally:
            run_xlsx.unlink(missing_ok=True)   # ephemeral: lives in Telegram, not the repo
    elif undelivered:
        log.error("All notification channels failed — jobs NOT marked, will retry next run.")
    store.save()   # also saves stale jobs remembered silently, and prunes

    try:
        from .report import write_dashboard
        write_dashboard(TRACKER_FILE, ROOT / "docs" / "index.html")
    except Exception as e:  # noqa: BLE001 — dashboard is cosmetic, never fatal
        log.warning("Dashboard generation failed: %s", e)

    # End-of-day run: send ONE Excel with every job sent that day (all runs).
    # Window 22:00–00:59 IST (GitHub can start scheduled runs late); once per day.
    if digest.is_end_of_day_run(now, end_hour_ist=DIGEST_HOUR_IST, window_minutes=DIGEST_WINDOW_MIN):
        _send_daily_digest(now)

    # Company health: warn (max once a day per company) about companies that
    # keep failing or keep returning 0 postings — the "silently broken" problem.
    _health_check(health_results, [c.name for c in configured], now)

    # deferred / undelivered jobs are intentionally not marked → they flow out next run
    if args.where == "pc":
        # One shared window: even one failed company keeps it open for all PC companies.
        # On the first incomplete run, persist the initial window anchor rather than
        # letting the default (yesterday) slide forward on the next attempt.
        advance = not failures and should_advance_pc_mark(undelivered, deferred)
        try:
            datetime.fromisoformat(mark.strip())
            valid_mark = True
        except ValueError:
            valid_mark = False
        if advance or not valid_mark:
            PC_MARK.parent.mkdir(parents=True, exist_ok=True)
            PC_MARK.write_text(scan_started.isoformat(timespec="seconds") + "\n", "utf-8")
        # Covered = read without error and every alertable job of it delivered; otherwise it is looked at again.
        waiting = {j.company for j in [*undelivered, *deferred]}
        looked |= first_look - set(failures) - waiting
        first_look_file().parent.mkdir(parents=True, exist_ok=True)
        first_look_file().write_text(json.dumps({"companies": sorted(looked)}, indent=1, ensure_ascii=False) + "\n", "utf-8")

    # Systemic failure signal for CI alerting
    if companies and len(failures) > len(companies) / 2:
        log.error("More than half of companies failed: %s", list(failures))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
