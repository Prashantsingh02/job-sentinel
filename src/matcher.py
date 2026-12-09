"""Filtering brain: exclusions, keywords, location policy, experience window.

Rules come from shared/REQUIREMENTS.md (source of truth). Summary:

1. Exclusions first: excluded companies (Zscaler), excluded titles
   (VP / Director / Executive / Head of / Principal ..., and sales roles).
2. Keywords:
   - A keyword in the TITLE always counts.
   - A keyword found only in the description counts only if the title looks
     like a security/technical role. This stops "Account Executive" at a
     security company from matching on boilerplate text.
   - Product codes (ZIA, ZPA, UVM) are specific, so for them any technical
     title (engineer/consultant/analyst/...) is enough. Phrase keywords
     ("security engineer") found only in the description need a
     security-sounding title.
3. Location: India (any work mode) OR remote that is open to India.
   - "Remote" is decided from the location + title only. The description is
     NOT used to make a job remote (that let New York jobs through).
   - A remote job whose location names a specific non-India place
     ("USA - Remote", "Remote, U.S.", "Distributed, Denver, CO") is rejected.
   - A remote job with no region at all ("Remote") is kept, tagged
     "region unclear".
   - Non-India jobs whose description demands US/UK/EU work authorization,
     citizenship or a security clearance are rejected.
4. Experience: the job's real requirement must be <= max years (3).
   - Only sentences that read like a requirement are used; "preferred / nice to
     have / bonus" sentences are ignored.
   - The LARGEST requirement among those sentences is used (previously the
     smallest number anywhere, which let "8+ years ... 2 years of Python" pass).
   - No stated requirement => kept, tagged "unspecified".
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass, field

from .models import Job

# ---------------------------------------------------------------- defaults ---

DEFAULT_EXCLUDE_COMPANIES = ["Zscaler"]

DEFAULT_EXCLUDE_TITLE_PATTERNS = [
    # leadership / executive
    r"\b(vp|svp|evp|avp)\b",
    r"\bvice\s+president\b",
    r"\bdirector\b",
    r"\bexecutive\b",
    r"\bhead\s+of\b",
    r"\bchief\b",
    r"\bprincipal\b",
    r"\bdistinguished\b",
    r"\bfellow\b",
    # sales (for now)
    r"\bsales\b",                      # "Sales Engineer", "Sales Manager" (not "Salesforce")
    r"\baccount\s+(executive|manager|director)\b",
    r"\bbusiness\s+development\b",
    r"\b(bdr|sdr)\b",
    r"\bcustomer\s+success\s+manager\b",
    r"\bsolutions?\s+engineer",       # pre-sales at security vendors (decided 2026-12-08)
]

# Companies where "Executive" is a job GRADE, not leadership (Prashant 2026-12-09). Macquarie's
# "Executive | Application Security Engineer" roles mostly ask 4-9 years: the experience check
# (0-3 years) decides, instead of the title rule hiding them all. "Executive Director" stays excluded.
_GRADE_EXECUTIVE_COMPANIES = {"macquarie"}
_GRADE_EXECUTIVE = re.compile(r"(?<!account )\bexecutive\b(?!\s+director)", re.IGNORECASE)

# Titles that clearly describe a security role.
_SECURITY_TITLE = re.compile(
    r"secur|cyber|\bsase\b|zero[\s-]*trust|\bsoc\b|\bsiem\b|vulnerab|exposure|"
    r"threat|firewall|infosec|appsec|detection|incident|\bedr\b|\bxdr\b|\bdlp\b|"
    r"zscaler|\bzia\b|\bzpa\b|\buvm\b|network",
    re.IGNORECASE,
)
# Titles that describe a technical role (enough for specific product codes).
_TECH_TITLE = re.compile(
    r"engineer|consultant|analyst|specialist|architect|administrator|\badmin\b|"
    r"developer|technician|support|operations|devops|\bsre\b",
    re.IGNORECASE,
)

_SENIOR_TITLE = re.compile(r"\b(senior|sr\.?|lead|staff|manager)\b", re.IGNORECASE)

# ---------------------------------------------------------------- keywords ---


def build_keyword_patterns(keywords: list[str]) -> list[tuple[str, re.Pattern]]:
    pats = []
    for kw in keywords:
        kw = (kw or "").strip()
        if not kw:
            continue
        escaped = re.escape(kw).replace(r"\ ", r"[\s\-]+")  # "network security" ~ "network-security"
        pats.append((kw, re.compile(rf"(?<![A-Za-z0-9]){escaped}(?![A-Za-z0-9])", re.IGNORECASE)))
    return pats


# ---------------------------------------------------------------- location ---

_INDIA_HINTS = re.compile(
    r"\b(india|bengaluru|bangalore|hyderabad|pune|mumbai|navi\s+mumbai|thane|chennai|"
    r"gurugram|gurgaon|noida|greater\s+noida|delhi|new\s+delhi|ncr|kolkata|ahmedabad|"
    r"gandhinagar|kochi|cochin|thiruvananthapuram|trivandrum|chandigarh|mohali|panchkula|"
    r"jaipur|indore|coimbatore|bhubaneswar|vadodara|nagpur|lucknow|mysuru|mysore|"
    r"visakhapatnam|vizag)\b",
    re.IGNORECASE,
)

_REMOTE_HINTS = re.compile(
    r"\b(remote|work\s*from\s*home|wfh|anywhere|distributed|telecommute|"
    r"home[\s-]*based|virtual)\b",
    re.IGNORECASE,
)

# Remote words trusted in a TITLE. "Distributed Systems" / "Virtualization" are technology,
# not a work mode, so only unambiguous words count there.
_TITLE_REMOTE_HINTS = re.compile(
    r"\b(remote|work\s*from\s*home|wfh|telecommute|home[\s-]*based)\b",
    re.IGNORECASE,
)

# "Remote - APAC (excluding India)": India is named but ruled out.
_INDIA_EXCLUDED = re.compile(
    r"\b(excluding|excludes?|except|outside(?:\s+of)?|not\s+(?:in|including|open\s+to)|non)[\s-]+india\b",
    re.IGNORECASE,
)

_GLOBAL_OK = re.compile(
    r"\b(global|globally|worldwide|world\s*wide|anywhere|apac|apj|asia[\s-]*pacific|asia|"
    r"international)\b",
    re.IGNORECASE,
)

# Words that carry no place information. Whatever is left after removing these
# (plus remote/global words) is treated as a named place.
_FILLER = re.compile(
    r"\b(remote|work\s*from\s*home|wfh|distributed|telecommute|home[\s-]*based|virtual|"
    r"fully|full|up\s+to|first|friendly|ok|okay|eligible|hybrid|flexible|flex|"
    r"onsite|on[\s-]*site|office|offices|location|locations|multiple|various|any|"
    r"and|or|the|in|only|based|from|within|country|countries|region|regions|team|"
    r"open|to|work|of|time|zone|timezone|tbd)\b",
    re.IGNORECASE,
)

_FOREIGN = r"(u\.?s\.?a?|united\s+states|canada|uk|united\s+kingdom|eu|european\s+union|australia|new\s+zealand)"
_WORK_AUTH = re.compile(
    rf"(authori[sz]ed\s+to\s+work\s+in\s+(?:the\s+)?{_FOREIGN}\b"
    rf"|eligib\w*\s+to\s+work\s+in\s+(?:the\s+)?{_FOREIGN}\b"
    rf"|\b{_FOREIGN}\s+work\s+(authori[sz]ation|permit|visa)"
    rf"|must\s+(?:currently\s+)?(?:reside|live|be\s+based|be\s+located)\s+in\s+(?:the\s+)?{_FOREIGN}\b"
    r"|\bu\.?s\.?\s+citizen(ship)?\b"
    r"|\bsecurity\s+clearance\b"
    r"|\bgreen\s+card\b)",
    re.IGNORECASE,
)

# Region locks written in the TITLE, e.g. "Security Engineer (US Only)", "SOC Analyst - EMEA".
# Short codes are case-sensitive so the English word "us" ("Join us") can't match.
_TITLE_REGION_CODES = re.compile(r"\b(US|USA|U\.S\.|UK|EU|EMEA|LATAM|ANZ|AMER|AMERICAS|NA|NAMER)\b")
_TITLE_REGION_NAMES = re.compile(
    r"\b(united\s+states|canada|united\s+kingdom|europe|germany|france|netherlands|ireland|"
    r"poland|spain|italy|israel|australia|new\s+zealand|singapore|japan|korea|brazil|mexico|"
    r"north\s+america|latin\s+america|middle\s+east)\b",
    re.IGNORECASE,
)


def _leftover_place(text: str) -> str:
    """Strip filler/remote/global words and punctuation; return what's left."""
    t = _GLOBAL_OK.sub(" ", text)
    t = _FILLER.sub(" ", t)
    t = re.sub(r"[^A-Za-z]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def location_ok(job: Job) -> tuple[bool, str]:
    """Policy: (India, any work mode) OR (remote open to India/global).

    Returns (accepted, note). Note is a short display tag such as
    "india · hybrid" / "remote · global" / "remote · region unclear",
    or the rejection reason.
    """
    loc = (job.location or "").strip()
    title = job.title or ""
    loc_title = f"{loc} {title}"

    if _INDIA_EXCLUDED.search(loc_title):
        return False, "india explicitly excluded"

    def _remote_words() -> bool:
        return bool(_REMOTE_HINTS.search(loc) or _TITLE_REMOTE_HINTS.search(title))

    if _INDIA_HINTS.search(loc_title):
        if job.remote or _remote_words():
            return True, "india · remote"
        if re.search(r"\bhybrid\b", loc_title, re.IGNORECASE):
            return True, "india · hybrid"
        return True, "india"

    is_remote = bool(job.remote) or _remote_words()
    if not is_remote:
        return False, "not india, not remote"

    # Non-India remote: work-authorization / citizenship / clearance demands => reject.
    if _WORK_AUTH.search(job.description or ""):
        return False, "remote but needs foreign work authorization/clearance"

    # Any named non-India place in the location => region-locked, even if a
    # global word is also present ("Remote - APAC (Singapore only)").
    if _leftover_place(loc):
        return False, f"remote but region-locked ({loc})"
    if _TITLE_REGION_CODES.search(title) or _TITLE_REGION_NAMES.search(title):
        return False, f"remote but region-locked in title ({title})"
    if _GLOBAL_OK.search(loc):
        return True, "remote · global"
    return True, "remote · region unclear"


# -------------------------------------------------------------- experience ---

_YRS = r"(?:years?|yrs?)"
_RANGE = re.compile(rf"(\d{{1,2}})\s*(?:-|–|—|to)\s*(\d{{1,2}})\s*\+?\s*{_YRS}", re.IGNORECASE)
_PLUS = re.compile(rf"(\d{{1,2}})\s*\+\s*{_YRS}", re.IGNORECASE)
_MINIMUM = re.compile(
    rf"(?:minimum|min\.?|at\s+least|over|more\s+than)\s*(?:of\s*)?(\d{{1,2}})\s*\+?\s*{_YRS}",
    re.IGNORECASE,
)
# "Years of experience: 8" / "Years of relevant experience - 5"
_YOE_COLON = re.compile(
    rf"{_YRS}\s+of\s+(?:\w+\s+){{0,2}}?experience\s*(?:required)?\s*[:\-–—]\s*(\d{{1,2}})",
    re.IGNORECASE,
)
_BARE = re.compile(
    rf"(\d{{1,2}})\s*{_YRS}\s+(?:[\w'-]+\s+){{0,4}}?(?:experience|working)\b"
    rf"|(\d{{1,2}})\s*{_YRS}\s+in\s+\w",
    re.IGNORECASE,
)

_NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
}
# "seven years" -> "7 years"; "five (5) years" -> "5 years"; "(5) years" -> "5 years"
_WORD_NUM = re.compile(
    r"\b(" + "|".join(_NUMBER_WORDS) + r")\b(?:\s*\(\s*\d{1,2}\s*\))?(?=\s*\+?\s*(?:plus\s+)?(?:years?|yrs?)\b)",
    re.IGNORECASE,
)
_PAREN_NUM = re.compile(r"\(\s*(\d{1,2})\s*\)(?=\s*\+?\s*(?:years?|yrs?)\b)", re.IGNORECASE)


def _normalize_numbers(text: str) -> str:
    text = _WORD_NUM.sub(lambda m: str(_NUMBER_WORDS[m.group(1).lower()]), text)
    return _PAREN_NUM.sub(r"\1", text)


# Sentences about the COMPANY ("With over 20 years of experience in cybersecurity, Acme is a
# leader") are not candidate requirements. Skip a sentence that talks about the company and
# never addresses the candidate.
_COMPANY_VOICE = re.compile(
    r"\b(we|we've|we're|our|us|company|organi[sz]ation|firm|founded|established|legacy|history|"
    r"leader|leading|trusted|serving|clients|customers|industry[\s-]+leading)\b",
    re.IGNORECASE,
)
_CANDIDATE_VOICE = re.compile(
    r"\b(you|your|you'll|you've|candidates?|applicants?|ideal|looking\s+for|seeking|requires?|"
    r"required|requirements?|must|minimum|min|qualifications?|should|need|needs|at\s+least)\b",
    re.IGNORECASE,
)

# Section headers in a job description. Bullets under a requirements header count as
# requirements even without the word "experience" ("7+ years in a security role").
_REQ_HEADER = re.compile(
    r"^\s*(?:basic\s+|minimum\s+|required\s+|key\s+)?(?:requirements?|qualifications?|"
    r"what\s+you(?:'ll|\s+will)?\s+(?:need|bring)|who\s+you\s+are|must[\s-]+haves?|"
    r"skills\s+(?:and|&)\s+experience|about\s+you|what\s+we(?:'re|\s+are)\s+looking\s+for)\b[^.]{0,40}$",
    re.IGNORECASE,
)
_PREF_HEADER = re.compile(
    r"^\s*(?:preferred|desired|bonus|nice[\s-]+to[\s-]+have|good[\s-]+to[\s-]+have|additional|plus)\b[^.]{0,40}$",
    re.IGNORECASE,
)
_OTHER_HEADER = re.compile(
    r"^\s*(?:responsibilities|what\s+you(?:'ll|\s+will)\s+do|benefits|perks|about\s+(?:us|the\s+(?:team|company|role))|"
    r"what\s+we\s+offer|why\s+join|our\s+(?:team|culture|benefits))\b[^.]{0,40}$",
    re.IGNORECASE,
)

# A sentence must look like a requirement for its numbers to count.
_REQ_CONTEXT = re.compile(
    r"experience|\bexp\b|require|qualification|minimum|\bmin\b|at\s+least|you\s+have|"
    r"you\s+bring|you\s+will\s+need|must\s+have|proven|hands[\s-]*on|track\s+record|"
    r"background\s+in|working\s+(in|with|on)",
    re.IGNORECASE,
)
_PREFERRED = re.compile(
    r"prefer|nice[\s-]+to[\s-]+have|good[\s-]+to[\s-]+have|bonus|desirable|ideally|"
    r"is\s+a\s+plus|would\s+be\s+a\s+plus|\bplus\s*:|\boptional\b",
    re.IGNORECASE,
)
# Split sentences, but not after abbreviations like "Min." / "e.g." / "i.e." / "approx.".
_SENTENCE_SPLIT = re.compile(
    r"(?<![Mm]in\.)(?<!e\.g\.)(?<!i\.e\.)(?<!pprox\.)(?<=[.;!?])\s+|\n+|\s+[•·]\s*"
)
_CLAUSE_END = re.compile(r"[,;:]")


def _is_preferred(sent: str, start: int, end: int) -> bool:
    """A number is 'preferred' (not a hard requirement) if a preferred-word appears
    earlier in the same sentence ("Preferred: 7+ years"), or later in the same
    clause ("5+ years preferred"). A soft word in a LATER clause does not cancel
    the requirement ("Requires 6+ years of experience, ideally with ZIA")."""
    if _PREFERRED.search(sent[:start]):
        return True
    rest = sent[end:]
    stop = _CLAUSE_END.search(rest)
    clause_rest = rest[: stop.start()] if stop else rest
    return bool(_PREFERRED.search(clause_rest))


def _numbers(sent: str, patterns) -> list[int]:
    """Numbers from the patterns, in priority order. A match overlapping an earlier
    pattern's match is skipped, so "3-5+ years" yields only the range's 3, not also 5."""
    out: list[int] = []
    taken: list[tuple[int, int]] = []
    for pat in patterns:
        for m in pat.finditer(sent):
            if any(m.start() < e and s < m.end() for s, e in taken):
                continue
            taken.append((m.start(), m.end()))
            num = next((g for g in m.groups() if g is not None), None)
            if num is None or _is_preferred(sent, m.start(), m.end()):
                continue
            out.append(int(num))
    return out


def experience_check(job: Job, max_years: int) -> tuple[bool, str]:
    """Keep the job if its stated required experience is <= max_years."""
    text = _normalize_numbers(job.description or "")
    reqs: list[int] = []
    company = (job.company or "").strip()
    company_pat = re.compile(rf"\b{re.escape(company)}\b", re.IGNORECASE) if company else None

    section = ""   # "req" under a requirements header, "pref" under a preferred header
    for sent in _SENTENCE_SPLIT.split(text):
        if not sent:
            continue
        if _REQ_HEADER.match(sent):
            section = "req"
            continue
        if _PREF_HEADER.match(sent):
            section = "pref"
            continue
        if _OTHER_HEADER.match(sent):
            section = ""
            continue
        if section == "pref":
            continue
        if not _REQ_CONTEXT.search(sent) and section != "req":
            continue
        about_company = _COMPANY_VOICE.search(sent) or (company_pat and company_pat.search(sent))
        if about_company and not _CANDIDATE_VOICE.search(sent):
            continue
        cands = [n for n in _numbers(sent, (_RANGE, _YOE_COLON, _MINIMUM, _PLUS)) if 0 <= n <= 20]
        if not cands:
            cands = [n for n in _numbers(sent, (_BARE,)) if 0 <= n <= 20]
        reqs += cands

    if not reqs:
        if _SENIOR_TITLE.search(job.title or ""):
            return True, "unspecified (senior-sounding title — verify)"
        return True, "unspecified"

    required = max(reqs)
    if required <= max_years:
        return True, f"min {required} yrs"
    return False, f"needs {required}+ yrs"


# ------------------------------------------------------------------ engine ---

@dataclass
class MatchConfig:
    keywords: list[str]
    max_experience_years: int = 3
    product_keywords: list[str] = field(default_factory=list)
    exclude_companies: list[str] = field(default_factory=lambda: list(DEFAULT_EXCLUDE_COMPANIES))
    exclude_title_patterns: list[str] = field(default_factory=lambda: list(DEFAULT_EXCLUDE_TITLE_PATTERNS))
    title_boost_keywords: list[str] = field(default_factory=list)


def clean_text(raw: str) -> str:
    if not raw:
        return ""
    txt = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw, flags=re.S | re.I)
    # keep list/paragraph breaks as sentence breaks before stripping tags
    txt = re.sub(r"</?(li|p|br|div|h\d|ul|ol|tr)\b[^>]*>", "\n", txt, flags=re.I)
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = html.unescape(txt)
    txt = re.sub(r"[ \t\r\f\v]+", " ", txt)
    return re.sub(r"\s*\n\s*", "\n", txt).strip()


class Matcher:
    def __init__(self, cfg: MatchConfig):
        self.cfg = cfg
        self.patterns = build_keyword_patterns(cfg.keywords)
        self.product_patterns = build_keyword_patterns(cfg.product_keywords)
        self.excluded_companies = {c.strip().lower() for c in cfg.exclude_companies if c and c.strip()}
        self.title_excludes = [re.compile(p, re.IGNORECASE) for p in cfg.exclude_title_patterns]

    def rejection_reason(self, job: Job) -> str:
        """Return '' if the job passes exclusions, else a short reason."""
        comp = (job.company or "").lower()
        # Whole-word match: excluding "Arm" must not hide "Armis".
        if any(re.search(rf"(?<![a-z0-9]){re.escape(ex)}(?![a-z0-9])", comp) for ex in self.excluded_companies):
            return "excluded company"
        title = job.title or ""
        if comp in _GRADE_EXECUTIVE_COMPANIES:
            title = _GRADE_EXECUTIVE.sub(" ", title)
        for pat in self.title_excludes:
            if pat.search(title):
                return f"excluded title ({pat.pattern})"
        return ""

    def evaluate(self, job: Job) -> bool:
        """Mutates job (matched_keywords, score, experience_note, location_note). Returns keep/drop."""
        if self.rejection_reason(job):
            return False

        job.description = clean_text(job.description)
        title = job.title or ""
        body = f"{job.department}\n{job.description}"
        security_title = bool(_SECURITY_TITLE.search(title))
        tech_title = bool(_TECH_TITLE.search(title))

        hits, score = [], 0
        for kw, pat in self.product_patterns:
            if pat.search(title):
                hits.append(kw)
                score += 3
            elif pat.search(body) and (security_title or tech_title):
                hits.append(kw)
                score += 1
        for kw, pat in self.patterns:
            if pat.search(title):
                hits.append(kw)
                score += 3
            elif pat.search(body) and security_title:
                hits.append(kw)
                score += 1
        if not hits:
            return False
        job.matched_keywords = hits

        ok_loc, loc_note = location_ok(job)
        if not ok_loc:
            return False
        job.location_note = loc_note

        ok_exp, exp_note = experience_check(job, self.cfg.max_experience_years)
        job.experience_note = exp_note
        if not ok_exp:
            return False

        # Remote first, then region-unclear remote, then hybrid, then onsite.
        # Tier weights dwarf keyword points, so work mode always decides order.
        if "remote" in loc_note and "unclear" not in loc_note:
            score += 100
        elif "unclear" in loc_note:
            score += 50
        elif "hybrid" in loc_note:
            score += 20
        if _SENIOR_TITLE.search(title):
            score -= 2
        job.score = score
        return True
