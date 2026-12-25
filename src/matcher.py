"""Filtering brain: exclusions, keywords, location policy, experience window.

Rules come from shared/REQUIREMENTS.md (source of truth). Summary:

1. Exclusions first: excluded companies (Zscaler), excluded titles
   (VP / Director / Executive / Head of / Principal ..., and sales roles).
2. Keywords:
   - A keyword in the TITLE always counts.
   - A keyword found only in the description counts only if the title looks
     like a security/technical role. This stops "Account Executive" at a
     security company from matching on boilerplate text.
   - Product codes (ZIA, ZPA, ZTNA) are specific, so for them any technical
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
   - Any job (India too) whose title or description asks for a US security
     clearance (TS/SCI, Top Secret, Secret, U.S./DoD/federal clearance) is rejected.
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
    # people managers and tech leads: not qualified yet (owner, 2026-12-10). Whole word only:
    # "Vulnerability Management Analyst" and "Managed Security" titles are NOT rejected.
    # Other senior words (Senior, Staff, Lead, Expert) are kept and tagged
    # "senior-sounding title — verify": some Staff roles ask only 1-2 years.
    # support roles (owner, 2026-12-10): exactly these three, nothing broader.
    # "Security Analyst", "Support Analyst", "Help Desk" etc. are NOT rejected by this rule.
    r"\btechnical\s+support\b",
    r"\bescalation\s+engineers?\b",
    r"\bcustomer\s+success\s+engineers?\b",
    r"\bmanagers?\b",
    r"\bmgr\b",                       # "Sr. Mgr - Security Operations"
    r"\btech(?:nical)?[\s-]*lead(?:ers?|s)?\b",   # Tech Lead, Tech-Lead, Technical Leader
    # sales (for now)
    r"\bsales\b",                      # "Sales Engineer", "Sales Manager" (not "Salesforce")
    r"\baccount\s+(executive|manager|director)\b",
    r"\bbusiness\s+development\b",
    r"\b(bdr|sdr)\b",
    r"\bcustomer\s+success\s+manager\b",
    r"\bsolutions?\s+engineer",       # pre-sales at security vendors (decided 2026-12-08)
    # offensive security / pentesting: not wanted (Rajat 2026-12-09)
    r"\bpen(?:etration)?[\s-]*test",  # "Penetration Testing", "Pen Tester", "Pen-test"
    r"\bpentest",
    r"\bethical\s+hack",
    r"\bred[\s-]*team",
    r"\boffensive\b",
    r"\bbug\s+bounty",
    r"\bvapt\b",                     # vulnerability assessment & penetration testing
    # threat research / threat intel / malware research: not wanted (owner, 2026-12-21, variants
    # included). Threat Hunter, SOC Analyst, Detection Engineer, Incident Response Analyst are
    # NOT rejected by these patterns.
    r"\bthreat[\s-]+researchers?\b",                                # Threat Researcher
    r"\bthreat[\s-]+research[\s-]+(?:engineers?|scientists?)\b",   # Threat Research Engineer/Scientist
    r"\bthreat[\s-]+intel(?:ligence)?[\s-]+analysts?\b",           # (Cyber) Threat Intelligence/Intel Analyst
    r"(?<![\w-])malware[\s-]+(?:researchers?|analysts?|engineers?)\b",  # Malware Researcher/Analyst/Engineer (not "Anti-Malware Engineer")
    r"(?<![\w-])malware[\s-]+reverse[\s-]+engineers?\b",            # Malware Reverse Engineer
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
    r"zscaler|\bzia\b|\bzpa\b|network",
    re.IGNORECASE,
)
# Titles that describe a technical role (enough for specific product codes).
_TECH_TITLE = re.compile(
    r"engineer|consultant|analyst|specialist|architect|administrator|\badmin\b|"
    r"developer|technician|support|operations|devops|\bsre\b",
    re.IGNORECASE,
)

_SENIOR_TITLE = re.compile(r"\b(senior|sr\.?|lead|leader|staff|manager|expert|head|principal)\b", re.IGNORECASE)

# A description shorter than this can't be trusted to state the experience requirement:
# the bot fetches the job page first (src/enrich.py) before deciding.
MIN_DESCRIPTION_CHARS = 600

# Product codes found only in the description count only near a security word: a short code can mean
# something else in another trade.
_SECURITY_NEAR = re.compile(r"secur|cyber|zscaler|zero[\s-]*trust|threat|vulnerab|firewall|\bsase\b|\bsse\b|proxy|\bdlp\b", re.IGNORECASE)
_NEAR_CHARS = 150


def _security_context(text: str, pat: re.Pattern) -> bool:
    for m in pat.finditer(text):
        if _SECURITY_NEAR.search(text[max(0, m.start() - _NEAR_CHARS): m.end() + _NEAR_CHARS]):
            return True
    return False


def is_senior_title(title: str) -> bool:
    return bool(_SENIOR_TITLE.search(title or ""))


def needs_detail(job: Job) -> bool:
    """True if the job passed with experience 'unspecified' on a description too short to trust."""
    return job.experience_note.startswith("unspecified") and len(job.description or "") < MIN_DESCRIPTION_CHARS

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

# Jobs that require a US security clearance (owner, 2026-12-22: they need US citizenship; skip them at
# every company and location, title or description). Matched: US clearance levels (TS/SCI, Top Secret,
# Secret, TS clearance) and U.S. / US government / DoD / federal (security) clearance. A bare "security
# clearance" (e.g. a Government of India check) is NOT enough here; for non-India remote jobs the older
# _WORK_AUTH rule above still rejects any "security clearance". Not counted: negated ("no", "does not
# require ...", "... not required") and preferred ("preferred", "nice to have", "a plus": owner to decide).
_US_GOV = r"(?:(?-i:US|U\.S\.?)|united\s+states|federal|(?-i:DoD|DOD)|department\s+of\s+defen[cs]e(?:\s*\(\s*(?-i:DoD)\s*\))?)"
_US_CLEARANCE = re.compile(
    r"\bts\s*/\s*sci\b"                                                          # TS/SCI
    r"|\btop[\s-]+secret\s*/\s*sci\b"                                            # Top Secret/SCI
    r"|\b(?:top[\s-]+)?secret(?:[\s-]+level)?(?:\s+security)?\s+clearance\b"     # (Top) Secret(-level) clearance
    r"|\bts\s+clearance\b"                                                       # TS clearance
    r"|\bclearance(?:\s+(?:level|required|requirements?|type))?\s*:\s*(?:yes\s*[-\u2013]\s*)?(?:top[\s-]+)?secret\b"  # Clearance: Secret
    rf"|\b{_US_GOV}(?:\s+(?:government|govt|gov))?(?:[\s-]+issued)?\s+(?:security\s+)?clearance\b"  # U.S./DoD/federal clearance
    rf"|\bsecurity\s+clearance\s+(?:from|by|with|through)\s+(?:the\s+)?{_US_GOV}",  # clearance from the U.S. government
    re.IGNORECASE,
)
_NEGATION_BEFORE = re.compile(r"\b(?:no|not|without|never|doesn'?t|don'?t|isn'?t|nor)\b(?:\s+[^\s.;,]+){0,2}\s*$", re.IGNORECASE)
_NEGATION_AFTER = re.compile(r"^[^.;,\n]{0,30}?\bnot\s+(?:be\s+)?(?:required|needed|necessary|mandatory)\b", re.IGNORECASE)
_PREFERRED_NEAR = re.compile(r"\b(?:preferred|nice[\s-]+to[\s-]+have|a\s+plus|desirable|advantageous)\b", re.IGNORECASE)
_REQUIRED_WORD = re.compile(r"\b(?:required|requires?|must|mandatory|need(?:s|ed)?)\b", re.IGNORECASE)
_NOT_REQUIRED = re.compile(r"\bnot\s+(?:be\s+)?(?:required|mandatory|needed)\b", re.IGNORECASE)


_CLR_CLAUSE_END = re.compile(r"[;,\n]|(?<![Uu])(?<![Uu]\.[Ss])\.")   # the dots in "U.S." don't end a clause


def _clause(text: str, start: int, end: int) -> str:
    """The clause around text[start:end]: up to the nearest . ; , or line break."""
    s0 = max((b.end() for b in _CLR_CLAUSE_END.finditer(text, 0, start)), default=0)
    nxt = _CLR_CLAUSE_END.search(text, end)
    return text[s0:nxt.start() if nxt else len(text)]


def needs_us_clearance(text: str) -> bool:
    """True if the text asks for a US security clearance (not negated, not merely preferred)."""
    text = text or ""
    for m in _US_CLEARANCE.finditer(text):
        before = text[max(0, m.start() - 60):m.start()]
        after = text[m.end():m.end() + 60]
        if _NEGATION_BEFORE.search(before) or _NEGATION_AFTER.search(after):
            continue
        # Only preferred: a preferred word in the clearance's own clause, and nothing there saying
        # it is required ("TS/SCI required, AWS a plus" is still required).
        clause = _clause(text, m.start(), m.end())
        if _PREFERRED_NEAR.search(clause) and not _REQUIRED_WORD.search(_NOT_REQUIRED.sub(" ", clause)):
            continue
        return True
    return False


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
# also "2 yrs - 6 yrs" and "2 years and maximum 6 years"
_RANGE = re.compile(rf"(\d{{1,2}})\s*(?:\+?\s*{_YRS}\s*)?(?:-|–|—|to|and\s+(?:a\s+)?max(?:imum)?(?:\s+of)?)\s*(\d{{1,2}})\s*\+?\s*{_YRS}", re.IGNORECASE)
_PLUS = re.compile(rf"(\d{{1,2}})\s*\+\s*{_YRS}", re.IGNORECASE)
_MINIMUM = re.compile(
    rf"(?:minimum|min\.?|at\s+least|over|more\s+than)\s*(?:of\s*)?(\d{{1,2}})\s*\+?\s*{_YRS}",
    re.IGNORECASE,
)
# "Five or more years" (after number words become digits: "5 or more years")
_OR_MORE = re.compile(rf"(\d{{1,2}})\s*(?:or\s+more|and\s+above|\+?\s*plus)\s+{_YRS}", re.IGNORECASE)
# "Years of experience: 8" / "Years of relevant experience - 5"
_YOE_COLON = re.compile(
    rf"{_YRS}\s+of\s+(?:\w+\s+){{0,2}}?experience\s*(?:required)?\s*[:\-–—]\s*(\d{{1,2}})",
    re.IGNORECASE,
)
# "Experience: 5 years" / "Exp - 5+ yrs" / "Experience Required: 4 Years"
_EXP_COLON = re.compile(
    rf"\b(?:experience|exp)\.?\s*(?:required|level|needed)?\s*[:\-–—]\s*(\d{{1,2}})\s*\+?\s*{_YRS}",
    re.IGNORECASE,
)
# The total counts, not just the relevant part: "Overall experience of 6 years and minimum 3 years of relevant
# work experience" needs 6 (FedEx; owner, 2026-12-25). Also "6 years overall, minimum 3 relevant", "Total 6 years ...".
_OVERALL = re.compile(
    rf"\b(?:overall|total)\s+(?:[\w'-]+\s+){{0,3}}?(?:experience|exp)\b\s*(?:\([^()\n]{{0,20}}\)\s*)?"
    rf"(?:(?:required|needed|should\s+be|must\s+be|is|of|at\s+least|minimum|min\.?|[:\-–—])\s*){{0,3}}(\d{{1,2}})\s*\+?\s*{_YRS}"
    rf"|(\d{{1,2}})\s*\+?\s*{_YRS}\s+(?:(?:of|in)\s+)?(?:overall|total)\b"
    rf"|\b(?:overall|total)\s*:?\s*(?:of\s+)?(\d{{1,2}})\s*\+?\s*{_YRS}",
    re.IGNORECASE,
)
# "a team with overall experience of 12 years", "up to 6 years overall": not what the candidate must have
_NOT_THE_CANDIDATE = re.compile(r"\b(?:(?:a|our|the|this)\s+(?:[\w-]+\s+)?team|founders?|leaders|up\s*to|upto|max(?:imum)?|less\s+than)\b", re.IGNORECASE)
_DEGREE_BEFORE = re.compile(r"\b(?:degree|diploma)\s*\(\s*$", re.IGNORECASE)
_DEGREE_AFTER = re.compile(r"\s+(?:of\s+)?(?:[\w'-]+\s+)?(?:degree|diploma)\b", re.IGNORECASE)
_BARE = re.compile(
    rf"(\d{{1,2}})\s*{_YRS}'?\s+(?:[\w'’-]+\s+){{0,4}}?(?:experience|exp\b|working)"
    rf"|(\d{{1,2}})\s*{_YRS}\s+in\s+\w",
    re.IGNORECASE,
)

_NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
}
# "seven years" -> "7 years"; "five (5) years" -> "5 years"; "Five or more years" -> "5 or more years"
_WORD_NUM = re.compile(
    r"\b(" + "|".join(_NUMBER_WORDS) + r")\b(?:\s*\(\s*\d{1,2}\s*\))?"
    r"(?=\s*\+?\s*(?:(?:or\s+more|plus|and\s+above)\s+)?(?:years?|yrs?)\b)",
    re.IGNORECASE,
)
_PAREN_NUM = re.compile(r"\(\s*(\d{1,2})\s*\)(?=\s*\+?\s*(?:years?|yrs?)\b)", re.IGNORECASE)


def _normalize_numbers(text: str) -> str:
    text = _WORD_NUM.sub(lambda m: str(_NUMBER_WORDS[m.group(1).lower()]), text)
    return _PAREN_NUM.sub(r"\1", text)


# A clause about the COMPANY ("With over 20 years of experience in cybersecurity, Acme is a
# leader", "For more than 75 years, our solutions...") is not a candidate requirement.
_COMPANY_VOICE = re.compile(
    r"\b(we|we've|we're|our|us|company|organi[sz]ation|firm|founded|established|legacy|history|"
    # "a leading provider", "market leader" -- but not "experience leading teams", "as a team leader"
    r"(?:a|the|global|market|world|industry|recognized|recognised)\s+leader|"
    r"(?:a|the|world'?s|globally|global|industry[\s-]+)\s*leading|leading\s+(?:provider|company|global|"
    r"supplier|manufacturer|brand|firm|bank|player|innovator|developer|maker)|"
    r"trusted|serving|clients|customers|in\s+business|"
    r"in\s+operation|profitab\w*|anniversary|growing\s+fast|since\s+\d{4})\b",
    re.IGNORECASE,
)
# In a requirements list, or in a line that starts with the years, words like "company", "history", "customers" are
# usually about the job ("5+ years' experience ... within a technology company", Airwallex; "8+ years ..., with a
# demonstrated history of ...", Okta). There only words that name the employer count (owner, 2026-12-25).
# "US" in capitals is the country.
_EMPLOYER_SPEAKING = re.compile(
    r"\b(?:we|we've|we're|our|(?-i:us)|founded|established|in\s+business|in\s+operation|in\s+the\s+market|trusted\s+by|anniversary|since\s+\d{4}|"
    r"(?:the|this)\s+company|company\s+with)\b", re.IGNORECASE)
_STARTS_WITH_YEARS = re.compile(rf"^\s*(?:[-–•*]\s*)?\d{{1,2}}\s*(?:(?:-|–|—|to)\s*\d{{1,2}}\s*)?\+?\s*{_YRS}\b", re.IGNORECASE)
_CANDIDATE_VOICE = re.compile(
    r"\b(you|your|you'll|you've|candidates?|applicants?|ideal|looking\s+for|seeking|requires?|"
    r"required|requirements?|must|minimum|min|qualifications?|should|need|needs|at\s+least|someone)\b",
    re.IGNORECASE,
)

# Headers, as a line of their own ("<h3>Requirements</h3>") or inline before a colon in text
# that a careers site flattened into one line ("... Required Qualifications: 3+ years ...").
_HEADER_WORDS = (
    r"(?:(?:basic|minimum|required|preferred|desired|additional|key|must|role|job|position)\s+)?"
    r"(?:qualifications?|requirements?|experience|skills(?:\s+(?:and|&)\s+experience)?)"
    r"|must[\s-]+haves?"
    r"|desired\s+candidate\s+profile|what\s+you(?:'ll|\s+will)?\s+(?:need|bring|do|offer)|who\s+you\s+are"
    r"|your\s+(?:profile|background|skills|experience)|you\s+have|candidate\s+profile|eligibility(?:\s+criteria)?"
    r"|nice[\s-]+to[\s-]+have|good[\s-]+to[\s-]+have|responsibilities|key\s+responsibilities"
    r"|benefits|perks|what\s+we\s+offer|about\s+(?:us|the\s+(?:role|team|company)|you)"
    r"|what\s+we(?:'re|\s+are)\s+looking\s+for|education(?:\s*(?:and|&|/)\s*(?:work\s+)?experience)?"
)
# Consumes the header itself, so "PREFERRED EXPERIENCE:" is split once, before PREFERRED.
# Headers start with a capital ("Required Qualifications:", "PREFERRED EXPERIENCE:"), so
# "Years of experience: 8" is not split.
_INLINE_HEADER = re.compile(rf"(?<=\S)[ \t]+((?=(?-i:[A-Z]))(?:{_HEADER_WORDS})\s*:)", re.IGNORECASE)
# "Role Requirements (Must-Have Skills)": a note in brackets may follow (Cloudflare)
_HEADER_LINE = re.compile(rf"^\s*(?P<h>(?:{_HEADER_WORDS})\s*(?:\([^()\n]*\))?)\s*(?::\s*(?P<rest>.*))?$", re.IGNORECASE | re.S)


_HEADER_MODIFIER = re.compile(r"(?:basic|minimum|required|preferred|desired|additional|key|must|role|job|position)",
                              re.IGNORECASE)


def _ends_section(line: str, section: str) -> bool:
    """An unknown heading ends "About us" and "Benefits", so that requirements below it are read ("About Us" ...
    "What Skills and Knowledge Will You Bring?" ... "At least 5 years", SentinelOne). Under Benefits, a short line may
    be just a benefit, so there the heading must end in ":" or "?"."""
    line = line.strip()
    if not 3 <= len(line) <= 70 or re.search(r"\d|[.!,;]$", line) or not re.match(r"[A-Z\"'(]", line):
        return False
    return line[-1] in ":?" or section == "about"


def _split_inline_header(m: re.Match) -> str:
    """Put an inline header on its own line, unless it is already at the start of a line after
    its own modifier word: "Preferred Qualifications:" on its own line must stay whole. (Before
    2026-12-10 it was split into "Preferred" + "Qualifications:", and the second part was read
    as a REQUIRED section, so preferred years rejected the job.)"""
    line_start = m.string.rfind("\n", 0, m.start()) + 1
    if _HEADER_MODIFIER.fullmatch(m.string[line_start:m.start()].strip()):
        return m.group(0)
    return "\n" + m.group(1)


def _section_of(header: str) -> str:
    h, _, note = header.lower().partition("(")
    if re.search(r"prefer|nice|good[\s-]+to|bonus", note) or re.match(r"\s*(?:optional|not\s+required)\s*\)", note):
        return "pref"            # "Skills (Preferred)", "Splunk skills (optional)"
    if re.match(r"what\s+you(?:'ll|\s+will)?\s+(?:need|bring|offer)", h):
        return "req"     # "What you offer" (Macquarie) lists requirements; "What we offer" is benefits
    if re.search(r"prefer|desired\s+(?!candidate)|nice|good[\s-]+to|bonus|additional", h):
        return "pref"
    if re.search(r"responsib|what\s+you(?:'ll|\s+will)\s+do", h):
        return ""
    if re.match(r"about\s+the\s+role", h):
        return "role"        # counts like requirements, but often opens with the employer about itself
    if re.search(r"about\s+(?:us|the\s+(?:team|company))", h):
        return "about"
    if re.search(r"benefit|perk|offer", h):
        return "other"
    return "req"


# A sentence must look like a requirement for its numbers to count (outside a requirements section).
_REQ_CONTEXT = re.compile(
    r"experience|\bexp\b|require|qualification|minimum|\bmin\b|at\s+least|you\s+have|"
    r"you\s+bring|you\s+will\s+need|must\s+have|proven|hands[\s-]*on|track\s+record|"
    r"background\s+in|working\s+(in|with|on)|or\s+more\s+years|"
    # a bullet that starts with "9 - 12 years in ..." / "5+ years of ..." is a requirement, also after
    # a short label ("Engineering depth: 6+ years in ...", Komodo Health)
    r"^\s*(?:[-–•*]\s*)?(?:[A-Za-z][A-Za-z &/-]{2,40}:\s*)?\d{1,2}\s*(?:(?:-|–|—|to)\s*\d{1,2}\s*)?\+?\s*(?:years?|yrs?)\s+(?:of|in)\b",
    re.IGNORECASE,
)
# Soft words BEFORE a number, in the same clause: "Preferred: 7+ years", "Ideally 5 years".
_PREFERRED_LEAD = re.compile(
    r"prefer|nice[\s-]+to[\s-]+have|good[\s-]+to[\s-]+have|bonus|desirable|ideally|\bplus\s*:|\boptional\b",
    re.IGNORECASE,
)
# Soft words AFTER a number, in the same clause: "5+ years preferred", "8 years is a plus".
_PREFERRED_TAIL = re.compile(
    r"prefer|nice[\s-]+to[\s-]+have|good[\s-]+to[\s-]+have|bonus|desirable|ideally|"
    r"is\s+a\s+plus|would\s+be\s+a\s+plus|an?\s+(?:added\s+)?advantage|\boptional\b",
    re.IGNORECASE,
)
_PREFERRED = _PREFERRED_TAIL   # kept for anything importing the old name
# Split sentences, but not after abbreviations like "Min." / "e.g." / "i.e." / "approx.".
_SENTENCE_SPLIT = re.compile(
    r"(?<![Mm]in\.)(?<!e\.g\.)(?<!i\.e\.)(?<!pprox\.)(?<=[.;!?])\s+|\n+|\s+[•·▪●*]\s*"
)
_CLAUSE_END = re.compile(r"[,;:]")
_CLAUSE_START = re.compile(r"[.;:!?•·▪●*\n(]")
_LOOKBACK = 90   # characters: soft words further back belong to another clause


def _clause_before(sent: str, start: int) -> str:
    window = sent[max(0, start - _LOOKBACK):start]
    cut = max((m.end() for m in _CLAUSE_START.finditer(window)), default=0)
    # A colon right before the number belongs to its own header ("Preferred: 7+ years").
    head = window[cut:]
    if cut and window[cut - 1] == ":":
        prev = window[:cut - 1]
        pcut = max((m.end() for m in _CLAUSE_START.finditer(prev)), default=0)
        head = prev[pcut:] + ":" + head
    return head


def _clause_after(sent: str, end: int) -> str:
    rest = sent[end:end + _LOOKBACK]
    stop = _CLAUSE_END.search(rest)
    return rest[: stop.start()] if stop else rest


def _is_preferred(sent: str, start: int, end: int) -> bool:
    """A number is 'preferred' (not a hard requirement) if a soft word is in the same clause:
    before it ("Preferred: 7+ years") or after it ("5+ years preferred"). Soft words in other
    clauses don't count ("Experience in X is a plus. At least 7 years ..." is a requirement)."""
    return bool(_PREFERRED_LEAD.search(_clause_before(sent, start))
                or _PREFERRED_TAIL.search(_clause_after(sent, end)))


_SENTENCE_END = re.compile(r"[.;!?\n•·▪●*]")


def _about_company(sent: str, start: int, end: int, company_pat, in_requirements: bool = False) -> bool:
    # To the end of the sentence (not just the clause): "With over 20 years of experience in
    # cybersecurity, Acme is a leader." names the company after the comma.
    rest = sent[end:end + _LOOKBACK]
    stop = _SENTENCE_END.search(rest)
    clause = _clause_before(sent, start) + sent[start:end] + (rest[: stop.start()] if stop else rest)
    voice = _EMPLOYER_SPEAKING if in_requirements or _STARTS_WITH_YEARS.match(sent) else _COMPANY_VOICE
    about = voice.search(clause) or (company_pat and company_pat.search(clause))
    return bool(about) and not _CANDIDATE_VOICE.search(clause)


_PATTERNS_STRONG = (_RANGE, _OVERALL, _YOE_COLON, _EXP_COLON, _MINIMUM, _OR_MORE, _PLUS)


def _numbers(sent: str, patterns, company_pat=None, in_requirements: bool = False) -> tuple[list[int], list[int]]:
    """(required, preferred) numbers from the patterns, in priority order. A match overlapping
    an earlier match is skipped, so "3-5+ years" yields only the range's 3, not also 5."""
    req: list[int] = []
    pref: list[int] = []
    taken: list[tuple[int, int]] = []
    for pat in patterns:
        for m in pat.finditer(sent):
            if any(m.start() < e and s < m.end() for s, e in taken):
                continue
            taken.append((m.start(), m.end()))
            num = next((g for g in m.groups() if g is not None), None)
            if num is None or not 0 <= int(num) <= 20:
                continue
            if _about_company(sent, m.start(), m.end(), company_pat, in_requirements):
                continue
            if pat is _OVERALL and (
                    _NOT_THE_CANDIDATE.search(_clause_before(sent, m.start()))
                    or _DEGREE_BEFORE.search(sent[: m.start()])            # "Bachelor degree (4 years total)"
                    or _DEGREE_AFTER.match(sent[m.end():])):              # "Total 4 years degree"
                continue
            (pref if _is_preferred(sent, m.start(), m.end()) else req).append(int(num))
    return req, pref


def experience_check(job: Job, max_years: int) -> tuple[bool, str]:
    """Keep the job if its stated required experience is <= max_years.

    Required numbers decide (the largest one). Preferred numbers never reject (owner,
    2026-12-10): a job that states ONLY preferred experience ("PREFERRED EXPERIENCE: 8-15
    years") is kept as 'unspecified' with the preferred years in the note.
    """
    text = _normalize_numbers((job.description or "").replace("\u2019", "'"))      # "What you’ll need"
    text = re.sub(r"\*{2,}|_{2,}", "", text)   # Markdown bold: "**Preferred Qualifications:**"
    text = _INLINE_HEADER.sub(_split_inline_header, text)   # flattened text: headers on own line
    reqs: list[int] = []
    prefs: list[int] = []
    company = (job.company or "").strip()
    company_pat = re.compile(rf"\b{re.escape(company)}\b", re.IGNORECASE) if company else None

    section = ""   # "req" / "pref" / "role" under such a header, "about" / "other" under About us / Benefits
    for sent in _SENTENCE_SPLIT.split(text):
        if not sent or not sent.strip():
            continue
        hm = _HEADER_LINE.match(sent)
        if hm and (hm.group("rest") is not None or len(sent.strip()) <= 60):
            section = _section_of(hm.group("h"))
            sent = (hm.group("rest") or "").strip()
            if not sent:
                continue
        if section in ("about", "other"):
            if _ends_section(sent, section):
                section = ""
            continue
        if section not in ("req", "pref", "role") and not _REQ_CONTEXT.search(sent):
            continue
        r, p = _numbers(sent, _PATTERNS_STRONG, company_pat, section in ("req", "pref"))
        if not r and not p:
            r, p = _numbers(sent, (_BARE,), company_pat, section in ("req", "pref"))
        if section == "pref":
            p, r = p + r, []
        reqs += r
        prefs += p

    if reqs:
        required = max(reqs)
        if required <= max_years:
            return True, f"min {required} yrs"
        return False, f"needs {required}+ yrs"
    # Owner rule (2026-12-10): only REQUIRED years can reject a job. "Preferred" years never
    # do; they are shown in the note so the owner can judge.
    senior = bool(_SENIOR_TITLE.search(job.title or ""))
    if prefs and min(prefs) <= max_years:
        return True, f"min {min(prefs)} yrs (preferred{'; senior-sounding title — verify' if senior else ''})"
    notes = []
    if senior:
        notes.append("senior-sounding title — verify")
    if prefs:
        notes.append(f"{min(prefs)}+ yrs preferred")
    return True, f"unspecified ({'; '.join(notes)})" if notes else "unspecified"


# ------------------------------------------------------------------ engine ---

@dataclass
class MatchConfig:
    keywords: list[str]
    max_experience_years: int = 3
    product_keywords: list[str] = field(default_factory=list)
    title_keywords: list[str] = field(default_factory=list)      # count in the title only, never in the description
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
        self.title_patterns = build_keyword_patterns(cfg.title_keywords)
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
        if needs_us_clearance(f"{title}\n{body}"):
            return False          # US security clearance = US citizenship (owner, 2026-12-22)
        security_title = bool(_SECURITY_TITLE.search(title))
        tech_title = bool(_TECH_TITLE.search(title))

        hits, score = [], 0
        for kw, pat in self.product_patterns:
            if pat.search(title):
                hits.append(kw)
                score += 3
            elif pat.search(body) and (security_title or (tech_title and _security_context(body, pat))):
                hits.append(kw)
                score += 1
        for kw, pat in self.patterns:
            if pat.search(title):
                hits.append(kw)
                score += 3
            elif pat.search(body) and security_title:
                hits.append(kw)
                score += 1
        for kw, pat in self.title_patterns:
            if pat.search(title):
                hits.append(kw)
                score += 3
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
        # Senior title and no stated experience: KEPT (owner, 2026-12-10), with the note
        # "unspecified (senior-sounding title — verify)" from experience_check().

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
