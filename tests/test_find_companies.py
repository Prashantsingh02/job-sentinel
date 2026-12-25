import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
import find_companies as F  # noqa: E402


def test_slugs():
    assert F.slugs("AT&T") == ["att"]
    assert F.slugs("Lowe's") == ["lowes"]
    assert F.slugs("Société Générale")[0] == "societegenerale"
    assert F.slugs("Merck & Co. (MSD)") == ["merck", "msd"]
    assert F.slugs("HP Inc.") == ["hp"]
    assert F.slugs("General Motors", ["gm"])[0] == "gm"
    assert "t" not in F.slugs("T-Mobile US")


def test_needs_india_jobs():
    assert F._summary("lever", "x", [("Security Engineer", "Austin, TX")]) is None
    h = F._summary("lever", "x", [("Security Engineer", "Bengaluru, India"), ("Chef", "Pune"), ("PM", "Paris")])
    assert (h["total"], h["india"], h["india_security"], h["examples"]) == (3, 2, 1, ["Security Engineer"])


def test_workday_found_from_robots(monkeypatch):
    calls = []
    facets = {"facets": [{"facetParameter": "locationCountry", "values": [{"descriptor": "India", "id": "in"}]}], "total": 900}

    def fake(method, url, **kw):
        calls.append(url)
        if url == "https://acme.wd5.myworkdayjobs.com/robots.txt":
            return "User-agent: *\nSitemap: https://acme.wd5.myworkdayjobs.com/AcmeCareers/siteMap.xml\n"
        if url.endswith("robots.txt"):
            return None
        body = kw["json"]
        if not body["appliedFacets"]:
            return facets
        if body["searchText"] == "security":          # page 1: jobs that only mention security in the text
            if body["offset"] == 0:
                return {"total": 21, "jobPostings": [{"title": "Data Engineer", "externalPath": f"/{i}"} for i in range(20)]}
            return {"total": 21, "jobPostings": [{"title": "SOC Analyst", "externalPath": "/soc"}]}
        if body["searchText"] == "SOC":               # the same job again
            return {"total": 1, "jobPostings": [{"title": "SOC Analyst", "externalPath": "/soc"}]}
        if body["searchText"]:
            return None
        return {"total": 120, "jobPostings": []}
    monkeypatch.setattr(F, "probe", fake)
    hits = F.try_workday("acme")
    assert hits == [{"ats": "workday", "slug": "acme", "workday_host": "acme.wd5.myworkdayjobs.com",
                     "workday_path": "AcmeCareers", "total": 900, "india": 120, "india_security": 1,
                     "examples": ["SOC Analyst"], "note": "incomplete: a search failed"}]     # no reply for "cyber", "identity"
    assert not any("wd12" in c for c in calls)        # stops after the wd number that has the company


def test_report_and_yaml(tmp_path):
    r = [{"name": "Acme", "tried": ["acme"], "error": "", "hits": [
        {"ats": "workday", "slug": "acme", "workday_host": "acme.wd5.myworkdayjobs.com", "workday_path": "C",
         "total": 9, "india": 3, "india_security": 1, "examples": ["SOC Analyst"]}]},
         {"name": "Nope", "tried": ["nope"], "error": "", "hits": []}]
    md = F.report(r)
    assert "workday_host: acme.wd5.myworkdayjobs.com" in md and "- Nope (tried: nope)" in md


def test_workday_titles_note_when_the_count_may_be_too_low(monkeypatch):
    def run(reply):
        monkeypatch.setattr(F, "probe", reply)
        return F._workday_security_titles("u", {})

    def limited(method, url, json):
        if json["searchText"] != "security":
            raise RuntimeError("rate limited (429)")
        return {"jobPostings": [{"title": "SOC Analyst", "externalPath": "/1"}]}
    assert run(lambda *a, **k: {"jobPostings": []}) == ([], "")                         # a real zero has no note
    assert run(lambda *a, **k: None) == ([], "incomplete: a search failed")
    assert run(limited) == (["SOC Analyst"], "incomplete: rate limited")                # the company is kept
    full = {"jobPostings": [{"title": "Security Guard", "externalPath": f"/{i}"} for i in range(20)]}
    assert run(lambda *a, **k: full)[1] == "at least: more hits than were read"


def test_report_shows_the_note_and_survives_a_pipe_in_a_title():
    hit = {"ats": "greenhouse", "slug": "a", "total": 9, "india": 3, "india_security": 1,
           "examples": ["Staff Engineer || Security"], "note": "incomplete: a search failed"}
    row = next(l for l in F.report([{"name": "A", "tried": ["a"], "error": "", "hits": [hit]}]).splitlines() if l.startswith("| A |"))
    assert row.count("|") == 8 and "1 (incomplete: a search failed)" in row


def test_workday_only_list_and_results_saved_as_it_goes(monkeypatch, tmp_path):
    lst, out = tmp_path / "l.txt", tmp_path / "r.md"
    lst.write_text("#! workday-only\nAcme\nBoom\n", "utf-8")
    hosts = []

    def fake(method, url, **kw):
        hosts.append(url.split("/")[2])
        if "boom" in url:
            raise KeyboardInterrupt                         # the window is closed half-way
    monkeypatch.setattr(F, "probe", fake)
    monkeypatch.setattr(sys, "argv", ["x", "--list", str(lst), "--out", str(out), "--workers", "1"])
    try:
        F.main()
    except KeyboardInterrupt:
        pass
    assert hosts and all(h.endswith("myworkdayjobs.com") for h in hosts)
    assert "Acme" in out.read_text("utf-8")


def test_list_file_parses():
    todo = F.read_list(ROOT / "config" / "find_list.txt")
    assert len(todo) >= 10 and all(name for name, _ in todo)
    assert all(isinstance(al, list) for _, al in todo)


def test_aliases_survive_stop_words():
    # Airbus's Workday name is "ag" and Schneider's is "se": both are also company suffixes (AG, SE)
    assert "ag" in F.slugs("Airbus", ["ag", "airbus"])
    assert "se" in F.slugs("Schneider Electric", ["schneiderelectric", "se"])


def test_exact_workday_board_is_read_without_guessing(monkeypatch):
    # Tricentis, 2026-12-26: guessing missed its board although real job links name it.
    import scripts.find_companies as F
    asked = []

    def fake(method, url, **kw):
        asked.append(url)
        if kw["json"]["appliedFacets"]:
            jobs = [{"title": "Product Security Engineer", "externalPath": "/job/1"}] if kw["json"]["searchText"] else []
            return {"total": 4, "jobPostings": jobs}
        return {"total": 90, "facets": [{"facetParameter": "locationCountry", "values": [{"descriptor": "India", "id": "in1"}]}],
                "jobPostings": []}
    monkeypatch.setattr(F, "probe", fake)
    r = F.find("Tricentis", ["tricentis.wd1.myworkdayjobs.com/Tricentis_Careers"], workday_only=True)
    h, = r["hits"]
    assert (h["workday_host"], h["workday_path"], h["india"], h["india_security"]) == (
        "tricentis.wd1.myworkdayjobs.com", "Tricentis_Careers", 4, 1)
    assert set(asked) == {"https://tricentis.wd1.myworkdayjobs.com/wday/cxs/tricentis/Tricentis_Careers/jobs"}
    monkeypatch.setattr(F, "probe", lambda *a, **k: None)
    r = F.find("Tricentis", ["tricentis.wd1.myworkdayjobs.com/Tricentis_Careers"])
    assert not r["hits"] and "tried: tricentis.wd1.myworkdayjobs.com/Tricentis_Careers" in F.report([r])
