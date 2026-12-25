"""config/dropped_companies.md must stay true (owner, 2026-12-26: "Keep that file very updated"): a company that goes
live leaves the lists, nobody is listed under two reasons, and the counts match the names."""
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DOC = (ROOT / "config/dropped_companies.md").read_text("utf-8")


def _key(name):
    return re.sub(r"[^a-z0-9]", "", re.sub(r"\(.*?\)", "", name.lower()))


def _names(text):
    return [re.sub(r"\s*\([^()]*\)$", "", x.strip()) for x in re.split(r",(?![^(]*\))", text) if x.strip()]


def _part(start, end):
    i = DOC.index("\n" + start)
    return DOC[i:DOC.index("\n" + end, i + 1)]


def _table(start, end):
    return [r.split("|")[1].strip() for r in _part(start, end).split("\n")
            if r.startswith("| ") and not r.startswith("| Company")]


def _counted(pattern):
    """A bold "... (N...):**" list: its names, checked against N."""
    m = re.search(pattern, DOC, re.S)
    assert m, f"list not found in the file (was the sentence around it reworded?): {pattern}"
    names = _names(m.group(2).replace("\n", " "))
    assert len(names) == int(m.group(1)), (pattern, len(names))
    return names


def groups():
    g = {"rejected": _table("## 1. ", "## 2. ") + _table("## 2. ", "## 3. ") + _table("### 4.3 ", "### 4.4 ") + ["Capco"]}
    waiting = []
    for row in _part("## 5. ", "## 6. ").split("\n"):
        cells = [c.strip() for c in row.strip("| ").split(" | ")]
        if len(cells) == 4 and cells[1].isdigit():
            names = _names(cells[2])
            assert len(names) == int(cells[1]), cells[0]
            waiting += names
    assert len(waiting) == int(re.search(r"## 5\. Considered, not yet added \((\d+)\)", DOC).group(1))
    g["waiting"] = waiting
    g["no security role"] = (
        _table("### 6.2 ", "### 6.3 ")
        + _counted(r"\| No security title that day \((\d+)\) \| (.*?) \|") + ["GlobalFoundries"]
        + _counted(r"no security job found that day \((\d+)\):\*\* (.*?)\.\n")
        + _counted(r"no security role seen that day, not added \((\d+); India postings in brackets\):\*\* (.*?)\.\nJudged")
        + _counted(r"Readable, no India security role that day, not added \((\d+)\):\*\* (.*?)\.\n")
        + _counted(r"no security title that day, not added \((\d+); India postings in brackets\):\*\* (.*?)\.\nAVEVA")
        + ["AVEVA", "Jabil"]
        + _counted(r"not added \((\d+); India postings the bot saw in brackets\):\*\* (.*?)\. lululemon")
        + _counted(r"role that day \((\d+); India postings the bot saw in brackets\):\*\* (.*?)\. Huawei")
        + _counted(r"in India that day, not added \((\d+); India postings seen by the finder\):\*\* (.*?)\.\nRead again"))
    g["unclear"] = ["JLL", "Epiq", "Brillio"]
    g["no India job"] = _table("### 4.5 ", "### 4.6 ") + _counted(r"Read, no India job \((\d+)\):\*\* (.*?)\.\n")
    g["not read"] = _table("### 4.6 ", "## 5. ")
    g["not found"] = (_counted(r"Not found under their name \((\d+)\):\*\* (.*?)\. \(Fujitsu")
                      + _counted(r"The remaining ones \((\d+)\):\*\* (.*?)\.\nClaude also"))
    return g


# Different companies whose names start alike: (listed here, live).
NOT_THE_SAME = {("Siemens Energy", "Siemens"), ("Hitachi Solutions", "Hitachi"), ("Intellect Design", "Intel"),
                ("Bureau Veritas", "Bureau"), ("Clariant", "Clari (Salesloft)"),
                ("Optiver", "Optiv"), ("Fresenius", "Fresenius Medical Care")}


def _live():
    """key -> name, also for the names in brackets: "RELX (LexisNexis, Elsevier)"."""
    out = {}
    for c in yaml.safe_load((ROOT / "config/companies.yaml").read_text("utf-8"))["companies"]:
        if c.get("enabled", True):
            for n in [c["name"], *[x for b in re.findall(r"\((.*?)\)", c["name"]) for x in re.split(r"[,/]", b)]]:
                if _key(n):
                    out[_key(n)] = c["name"]
    return out


def test_no_live_company_is_listed_as_not_added():
    # Also names that start alike: "First Citizens" was listed as not found while "First Citizens India" was live.
    live, bad = _live(), []
    for group, names in groups().items():
        for n in names:
            k = _key(n)
            hit = live.get(k) or next((v for x, v in live.items() if min(len(k), len(x)) >= 5
                                       and (x.startswith(k) or k.startswith(x))), None)
            if hit and (n, hit) not in NOT_THE_SAME:
                bad.append((group, n, hit))
    assert bad == []


def test_every_company_has_one_reason():
    seen, twice = {}, []
    for k, names in groups().items():
        for n in names:
            if _key(n) in seen:
                twice.append((n, seen[_key(n)], k))
            seen[_key(n)] = k
    assert twice == []


def test_overview_counts_match_the_lists():
    rows = dict(re.findall(r"^\| \*\*(.+?)\*\* \| (\d+) \|", _part("## Where things stand", "## How this list"), re.M))
    assert {k: int(v) for k, v in rows.items()} == {
        "Rejected": len(groups()["rejected"]), "Waiting for something": len(groups()["waiting"]),
        "Hires in India, no security role seen": len(groups()["no security role"]),
        "Unclear": len(groups()["unclear"]), "No India job": len(groups()["no India job"]),
        "Job list not read": len(groups()["not read"]), "Job site not found": len(groups()["not found"])}
