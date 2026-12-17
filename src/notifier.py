"""Delivery channels: Telegram (primary) and SMTP email (optional fallback).

Edge cases handled:
- Telegram hard-caps messages at 4096 chars → we chunk on job boundaries.
- Job titles routinely contain Markdown-hostile chars ((), [], -, |) →
  we send HTML parse mode and escape, which is far more robust than MarkdownV2.
- Telegram rate limit (~30 msgs/sec, 20/min per group) → small sleep per chunk.
- Notifier failures NEVER crash the run; jobs stay unmarked so they retry
  next run (delivery is at-least-once by design).
"""
from __future__ import annotations

import html
import logging
import os
import re
import smtplib
import time
from email.mime.text import MIMEText

import requests

from .models import Job
from . import search_profile

log = logging.getLogger("notify")

TG_LIMIT = 4000  # headroom under the 4096 hard cap


MAX_FIELD = 300   # cap free-text fields BEFORE building HTML, so a block never needs cutting


def _esc(s: str, limit: int = MAX_FIELD) -> str:
    s = s or ""
    if len(s) > limit:
        s = s[: limit - 1] + "…"
    return html.escape(s, quote=False)


def _esc_attr(url: str) -> str:
    """Escape a URL for an HTML attribute (a raw '"' would end href="..." and Telegram
    would reject the whole message with 'can't parse entities', every run)."""
    return html.escape(url or "", quote=True)


def _strip_html(text: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", text))


def format_job_html(j: Job) -> str:
    kw = ", ".join(j.matched_keywords[:6])
    lines = [
        f"🏢 <b>{_esc(j.company)}</b> — <a href=\"{_esc_attr(j.url)}\">{_esc(j.title)}</a>",
        f"📍 {_esc(j.location or 'Location not listed')}"
        + (f"  ·  {_esc(j.location_note)}" if j.location_note else ""),
        f"🎯 {_esc(kw)}   ⏳ {_esc(j.experience_note)}",
    ]
    if j.posted_at:
        lines.append(f"🗓 {_esc(j.posted_at)}")
    return "\n".join(lines)


def chunk_messages(header: str, blocks: list[str], limit: int = TG_LIMIT) -> list[str]:
    return [m for m, _ in chunk_messages_indexed(header, blocks, limit)]


def chunk_messages_indexed(header: str, blocks: list[str], limit: int = TG_LIMIT) -> list[tuple[str, list[int]]]:
    """Like chunk_messages, but also returns which block indexes each message carries,
    so the caller knows exactly which jobs reached the user."""
    out: list[tuple[str, list[int]]] = []
    cur, idx = header, []
    for i, b in enumerate(blocks):
        if len(b) > limit:   # pathological single block: send it as plain text, never cut inside a tag
            b = _strip_html(b)[: limit - 20] + "…"
            b = html.escape(b, quote=False)
        if len(cur) + len(b) + 2 > limit:
            out.append((cur, idx))
            cur, idx = b, [i]
        else:
            cur = f"{cur}\n\n{b}" if cur else b
            idx.append(i)
    if cur:
        out.append((cur, idx))
    return out


def _chat_ids() -> list[str]:
    """TELEGRAM_CHAT_ID supports multiple recipients: '12345,67890' (you + friend)."""
    raw = os.environ.get("TELEGRAM_CHAT_ID", "")
    return [c.strip() for c in raw.split(",") if c.strip()]


def _post_message(token: str, chat_id: str, text: str, html_mode: bool = True):
    payload = {"chat_id": chat_id, "text": text, "disable_web_page_preview": True}
    if html_mode:
        payload["parse_mode"] = "HTML"
    return requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json=payload, timeout=20)


def _send_one(token: str, chat_id: str, msg: str) -> None:
    """Send one message; raises on failure. A 429 waits and retries once. A 400 (Telegram
    could not parse the HTML) is retried once as plain text, so one odd job title can
    never block a batch forever."""
    r = _post_message(token, chat_id, msg)
    if r.status_code == 429:
        try:
            retry = (r.json().get("parameters") or {}).get("retry_after", 3)
        except ValueError:
            retry = 3
        time.sleep(min(float(retry), 60) + 1)
        r = _post_message(token, chat_id, msg)
    if r.status_code == 400:
        log.warning("Telegram rejected HTML for chat %s; resending as plain text.", chat_id)
        r = _post_message(token, chat_id, _strip_html(msg), html_mode=False)
    r.raise_for_status()


def send_telegram_indexed(jobs: list[Job]) -> set[int]:
    """Send jobs to every chat. Returns the indexes of jobs that reached AT LEAST one chat."""
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chats = _chat_ids()
    if not token or not chats:
        log.warning("Telegram not configured (TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID).")
        return set()

    header = f"🔔 <b>Job Sentinel</b> — {len(jobs)} new {search_profile.label()} role(s)"
    blocks = [format_job_html(j) for j in jobs]
    delivered: set[int] = set()
    for chat_id in chats:
        for msg, idx in chunk_messages_indexed(header, blocks):
            try:
                _send_one(token, chat_id, msg)
                delivered.update(idx)
                time.sleep(1.2)
            except Exception as e:  # noqa: BLE001 — delivery must not kill the run
                log.error("Telegram send to %s failed: %s", chat_id, e)
    return delivered


def send_telegram(jobs: list[Job]) -> bool:
    """True if every job reached at least one chat."""
    return len(send_telegram_indexed(jobs)) == len(jobs) and bool(jobs)


def send_telegram_text(text: str) -> bool:
    """Send one plain HTML message (e.g. the health warning) to every chat. True if any got it."""
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chats = _chat_ids()
    if not token or not chats or not text:
        return False
    ok = False
    for chat_id in chats:
        try:
            r = requests.post(
                f"https://api.telegram.org/bot{token}/sendMessage",
                json={"chat_id": chat_id, "text": text[:TG_LIMIT], "parse_mode": "HTML",
                      "disable_web_page_preview": True},
                timeout=20,
            )
            r.raise_for_status()
            ok = True
            time.sleep(1.2)
        except Exception as e:  # noqa: BLE001 — never crash the run
            log.error("Telegram text to %s failed: %s", chat_id, e)
    return ok


def send_telegram_excel(filepath: str, caption: str) -> bool:
    """Send the compiled Excel as a document to every configured chat.

    Telegram bot upload cap is 50 MB — our workbook is a few hundred KB, safe.
    """
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chats = _chat_ids()
    if not token or not chats:
        return False
    ok = False
    for chat_id in chats:
        try:
            with open(filepath, "rb") as fh:
                r = requests.post(
                    f"https://api.telegram.org/bot{token}/sendDocument",
                    data={"chat_id": chat_id, "caption": caption[:1000]},
                    files={"document": (os.path.basename(filepath), fh,
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
                    timeout=60,
                )
            r.raise_for_status()
            ok = True
            time.sleep(1.2)
        except Exception as e:  # noqa: BLE001
            log.error("Excel send to %s failed: %s", chat_id, e)
    return ok


def send_email(jobs: list[Job]) -> bool:
    host = os.environ.get("SMTP_HOST", "").strip()
    if not host:
        return False
    user = os.environ.get("SMTP_USER", "")
    pwd = os.environ.get("SMTP_PASS", "")
    to = os.environ.get("EMAIL_TO", user)
    try:
        body = "\n\n".join(
            f"{j.company} — {j.title}\n{j.location}\nKeywords: {', '.join(j.matched_keywords)}"
            f"\nExperience: {j.experience_note}\n{j.url}"
            for j in jobs
        )
        msg = MIMEText(body, "plain", "utf-8")
        msg["Subject"] = f"Job Sentinel: {len(jobs)} new {search_profile.label()} roles"
        msg["From"], msg["To"] = user, to
        with smtplib.SMTP(host, int(os.environ.get("SMTP_PORT", "587")), timeout=30) as s:
            s.starttls()
            s.login(user, pwd)
            s.send_message(msg)
        return True
    except Exception as e:  # noqa: BLE001
        log.error("Email send failed: %s", e)
        return False


def notify(jobs: list[Job]) -> list[Job]:
    """Send jobs; return the jobs that were delivered by at least one channel.

    Only delivered jobs get marked as seen, so a failure halfway through a batch
    re-sends just the undelivered jobs next run (not the ones you already got).
    Email is a FALLBACK (as the README says): it carries only the jobs Telegram
    could not deliver. Set EMAIL_MODE=always to get every job by email too.
    """
    if not jobs:
        return []
    got = send_telegram_indexed(jobs)
    always = os.environ.get("EMAIL_MODE", "").strip().lower() == "always"
    missing = [j for i, j in enumerate(jobs) if i not in got]
    to_email = jobs if always else missing
    if to_email and send_email(to_email):
        got.update(i for i, j in enumerate(jobs) if any(j is m for m in to_email))
    return [j for i, j in enumerate(jobs) if i in got]
