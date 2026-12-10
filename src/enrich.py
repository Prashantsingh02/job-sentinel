"""Fetch a job's own page when the job board gave too little text to judge it.

Some boards list jobs with a short summary or no description at all (Eightfold, Oracle,
Google/Apple snippets, Macquarie "Executive" roles). Such a job usually passes the
experience check as "unspecified" only because the text is missing. Before it is sent,
the bot opens the job page once, takes the posting text (schema.org JobPosting JSON-LD
when the page has it, else the page text), and judges the job again.

Added 2026-12-09 (Rajat): "unspecified experience, but the description says it".
"""
from __future__ import annotations

import html
import json
import logging
import re

from .http_client import HttpError, get_text
from .matcher import clean_text
from .models import Job

log = logging.getLogger("enrich")

MAX_PER_COMPANY = 10          # job pages opened per company per run (politeness + run time)
MAX_TEXT = 20000
_LD_JSON = re.compile(r"""<script[^>]*type=["']application/ld\+json["'][^>]*>(.*?)</script>""", re.I | re.S)


def _job_postings(node):
    """Yield every JobPosting object inside a parsed JSON-LD value (lists and @graph included)."""
    if isinstance(node, list):
        for x in node:
            yield from _job_postings(x)
    elif isinstance(node, dict):
        kind = node.get("@type")
        kinds = kind if isinstance(kind, list) else [kind]
        if "JobPosting" in kinds:
            yield node
        if "@graph" in node:
            yield from _job_postings(node["@graph"])


def page_posting(page: str) -> tuple[str, str]:
    """Return (description text, datePosted) from a job page. JSON-LD first, page text otherwise."""
    for block in _LD_JSON.findall(page or ""):
        try:
            data = json.loads(html.unescape(block.strip()) if block.lstrip().startswith("&") else block.strip())
        except (ValueError, TypeError):
            continue
        for jp in _job_postings(data):
            parts = [jp.get(k) for k in ("description", "qualifications", "experienceRequirements",
                                          "responsibilities")]
            text = "\n".join(clean_text(html.unescape(p)) for p in parts if isinstance(p, str) and p)
            if text.strip():
                return text[:MAX_TEXT], str(jp.get("datePosted") or "")[:10]
    return clean_text(page or "")[:MAX_TEXT], ""


def add_detail(job: Job) -> bool:
    """Fill job.description (and posted_at, if missing) from the job's own page. True if text grew."""
    try:
        page = get_text(job.url)
    except HttpError as e:
        log.info("%s: job page %s not fetched: %s", job.company, job.url, e)
        return False
    text, posted = page_posting(page)
    if not job.posted_at and re.fullmatch(r"\d{4}-\d{2}-\d{2}", posted or ""):
        job.posted_at = posted
    if len(text) <= len(job.description or ""):
        return False
    old = (job.description or "").strip()
    job.description = text if not old or old in text else f"{old}\n{text}"
    return True
