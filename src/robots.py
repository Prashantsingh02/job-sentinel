"""robots.txt rules, matched the same way on every Python version (RFC 9309).

Python's urllib.robotparser only follows RFC 9309 from Python 3.13. On 3.11 (owner's PC) and
3.12 (GitHub Actions) it uses the FIRST matching line and ignores the * and $ wildcards, so
pages a site disallows were reported as allowed (review 2026-12-10):
    Allow: /            then  Disallow: /jobs/     -> /jobs/1 opened on 3.11/3.12
    Disallow: /*?jobId=                            -> /JobDetail?jobId=5 opened on 3.11/3.12
This module does the matching itself:
  * the groups for our own name ("JobSentinel", "jobsentinel/1.0", ...) are used if present,
    combined; else the "*" group. Only a User-agent line that follows rule lines starts a new
    group, so "Sitemap:" or "Crawl-delay:" lines between User-agent lines don't split it;
  * the longest matching rule wins; if an Allow and a Disallow match equally long, Allow wins;
  * "*" matches any characters, "$" at the end anchors the end of the URL (matched step by
    step, no regex, so no rule can make a check hang);
  * no matching rule = allowed; an empty "Disallow:" is no rule;
  * Crawl-delay (not part of RFC 9309, but sites use it) is read from the chosen group.
It offers can_fetch(agent, url) and crawl_delay(agent) like urllib.robotparser.RobotFileParser.
"""
from __future__ import annotations

import re
from urllib.parse import unquote, urlsplit

OUR_AGENT = "jobsentinel"   # product token in our User-Agent ("... JobSentinel/1.0")
_KEYS = {"useragent": "user-agent", "allow": "allow", "disallow": "disallow", "crawldelay": "crawl-delay"}


def _path_of(url: str) -> str:
    p = urlsplit(url)
    path = p.path or "/"
    if p.query:
        path += "?" + p.query
    return unquote(path)


def _matches(rule: str, path: str) -> bool:
    """RFC 9309 match: '*' = any characters, a final '$' = end of path, otherwise the rule only
    has to match the START of the path. Step-by-step (no regex), so a rule with many '*' can
    never make the check hang (review 2026-12-10: a regex took minutes on such a rule)."""
    if rule.endswith("$"):
        pat = unquote(rule[:-1])
    else:
        pat = unquote(rule) + "*"          # prefix match = the rule followed by "anything"
    p = s = 0
    star, mark = -1, 0
    while s < len(path):
        if p < len(pat) and pat[p] == "*":
            star, mark = p, s
            p += 1
        elif p < len(pat) and pat[p] == path[s]:
            p += 1
            s += 1
        elif star != -1:                   # retry: let the last '*' eat one more character
            p = star + 1
            mark += 1
            s = mark
        else:
            return False
    while p < len(pat) and pat[p] == "*":
        p += 1
    return p == len(pat)


_COLON_KEY = re.compile(r"([A-Za-z _-]+?)\s*:(.*)")


def _key_value(line: str) -> tuple[str, str] | None:
    """('user-agent' | 'allow' | 'disallow' | 'crawl-delay' | other, value). Accepts common
    slips that sites make: "useragent", "User Agent", "user_agent", a missing colon
    ("Disallow /x"). This follows what the site meant, both ways: a sloppy Disallow is obeyed,
    and so is a sloppy Allow (a strict RFC 9309 reader would ignore both)."""
    m = _COLON_KEY.match(line)
    if m:                                  # "Disallow: /x", "User Agent: *", "Disallow: /a:b"
        key, value = m.group(1), m.group(2)
    else:                                  # no colon after the key: "Disallow /x", "Disallow /a:b"
        parts = line.split(None, 1)
        if len(parts) != 2:
            return None
        key, value = parts
    norm = "".join(ch for ch in key.lower() if ch.isalpha())
    return _KEYS.get(norm, norm), value.strip()


class Rules:
    def __init__(self, text: str = ""):
        # agent -> list of (allow?, rule text); agent -> crawl delay
        self._rules: dict[str, list[tuple[bool, str]]] = {}
        self._delay: dict[str, float] = {}
        self._parse((text or "").lstrip("\ufeff"))

    def _parse(self, text: str) -> None:
        agents: list[str] = []
        had_rules = False   # a User-agent line AFTER rule lines starts a new group (RFC 9309);
        #                     other lines (Sitemap:, Crawl-delay:, unknown) never split a group
        for raw in text.splitlines():
            line = raw.split("#", 1)[0].strip()
            kv = _key_value(line) if line else None
            if kv is None:
                continue
            key, value = kv
            if key == "user-agent":
                if had_rules:
                    agents, had_rules = [], False
                agents.append(value.lower())
            elif key in ("allow", "disallow"):
                if not agents:
                    continue                 # rule outside any group: ignored (RFC 9309)
                had_rules = True
                if key == "disallow" and not value:
                    continue                 # "Disallow:" with nothing = no rule
                for a in agents:
                    self._rules.setdefault(a, []).append((key == "allow", value))
            elif key == "crawl-delay" and agents:
                try:
                    d = float(value)
                except ValueError:
                    continue
                if d != d:                   # NaN
                    continue
                for a in agents:
                    self._delay[a] = max(self._delay.get(a, 0.0), d)

    def _groups(self) -> list[str]:
        """Every group naming us ("JobSentinel", any case, optional "/version"), combined;
        if there is none, the "*" group; else nothing. (Callers pass an agent argument for
        compatibility with urllib.robotparser; we always identify as JobSentinel.)"""
        names = self._rules.keys() | self._delay.keys()
        ours = [g for g in names if g.split("/", 1)[0].strip() == OUR_AGENT]
        if ours:
            return ours
        return ["*"] if "*" in names else []

    def can_fetch(self, agent: str, url: str) -> bool:
        path = _path_of(url)
        if path.split("?", 1)[0] == "/robots.txt":
            return True
        best_len, allowed = -1, True
        for g in self._groups():
            for allow, rule in self._rules.get(g, []):
                if not rule or not _matches(rule, path):
                    continue
                n = len(rule)
                if n > best_len or (n == best_len and allow):
                    best_len, allowed = n, allow
        return allowed

    def crawl_delay(self, agent: str) -> float | None:
        delays = [self._delay[g] for g in self._groups() if g in self._delay]
        return max(delays) if delays else None
