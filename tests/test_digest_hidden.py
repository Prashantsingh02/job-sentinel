"""Claude's hidden tests for TASK-001 (written to the spec, run against Gemini's digest.py)."""
import datetime, json, os
from zoneinfo import ZoneInfo
import openpyxl, pytest
from src import digest
from src.models import Job

IST = ZoneInfo("Asia/Kolkata")
SPEC_KEYS = {"job_id", "sent_date", "sent_time", "company", "title", "url", "location",
             "location_note", "experience", "keywords", "score"}


def job(company="Acme", title="Security Engineer", **kw):
    j = Job(company=company, title=title, url=kw.pop("url", f"https://x/{company}/{title}"), **kw)
    return j


def test_h1_real_job_fingerprint_and_exact_keys(tmp_path):
    p = tmp_path / "s.jsonl"
    j = job(location="Pune, India")
    j.location_note = "india · hybrid"; j.matched_keywords = ["ZIA", "ZPA"]; j.experience_note = "min 2 yrs"; j.score = 120
    digest.record_sent(p, [j], datetime.datetime(2026, 3, 1, 9, 0, tzinfo=IST))
    rec = json.loads(p.read_text(encoding="utf-8").strip())
    assert set(rec) == SPEC_KEYS
    assert rec["job_id"] == j.fingerprint and rec["keywords"] == "ZIA, ZPA" and rec["location_note"] == "india · hybrid"


def test_h2_aware_non_ist_zone_converted(tmp_path):
    p = tmp_path / "s.jsonl"
    ny = datetime.datetime(2026, 7, 1, 15, 0, tzinfo=ZoneInfo("America/New_York"))  # = 19:00 UTC = 00:30 IST next day
    digest.record_sent(p, [job()], ny)
    r = digest.load_day(p, datetime.date(2026, 7, 2))
    assert len(r) == 1 and r[0]["sent_time"] == "00:30"


def test_h3_non_object_json_and_missing_fields_skipped(tmp_path):
    p = tmp_path / "s.jsonl"
    p.write_text('[1,2]\n"str"\n{"job_id":"a"}\n{"job_id":"b","sent_date":"2026-01-05"}\n', encoding="utf-8")
    r = digest.load_day(p, datetime.date(2026, 1, 5))
    assert [x["job_id"] for x in r] == ["b"]


def test_h4_prune_missing_file_returns_0_and_creates_nothing(tmp_path):
    p = tmp_path / "nope.jsonl"
    assert digest.prune_log(p, datetime.date(2026, 1, 1)) == 0
    assert not p.exists()


def test_h5_no_temp_files_left_behind(tmp_path):
    p = tmp_path / "s.jsonl"
    digest.record_sent(p, [job()], datetime.datetime(2026, 1, 1, 10, tzinfo=IST))
    digest.prune_log(p, datetime.date(2026, 1, 2))
    digest.build_digest_workbook([], tmp_path / "d.xlsx", datetime.date(2026, 1, 2))
    assert sorted(f.name for f in tmp_path.iterdir()) == ["d.xlsx", "s.jsonl"]


def test_h6_sort_ties_title_az_and_numbering(tmp_path):
    recs = [{"company": "Same", "title": t, "url": "https://x", "score": 5} for t in ["zeta", "Alpha", "beta"]]
    out = digest.build_digest_workbook(recs, tmp_path / "d.xlsx", datetime.date(2026, 1, 1))
    ws = openpyxl.load_workbook(out)["Daily digest"]
    assert [ws.cell(row=r, column=3).value for r in (2, 3, 4)] == ["Alpha", "beta", "zeta"]
    assert [ws.cell(row=r, column=1).value for r in (2, 3, 4)] == [1, 2, 3]


def test_h7_long_url_no_hyperlink(tmp_path):
    long_url = "https://x/" + "a" * 2100
    out = digest.build_digest_workbook([{"company": "C", "title": "T", "url": long_url, "score": 1}],
                                       tmp_path / "d.xlsx", datetime.date(2026, 1, 1))
    ws = openpyxl.load_workbook(out)["Daily digest"]
    assert ws.cell(row=2, column=3).hyperlink is None


def test_h8_missing_and_none_fields_do_not_crash(tmp_path):
    out = digest.build_digest_workbook([{"title": "Only title", "score": None}, {}],
                                       tmp_path / "d.xlsx", datetime.date(2026, 1, 1))
    ws = openpyxl.load_workbook(out)["Daily digest"]
    assert ws.max_row == 3


def test_h9_formula_injection_all_text_columns(tmp_path):
    rec = {"company": "+evil", "title": "-x", "url": "https://x", "location": "@loc",
           "location_note": "=n", "experience": "+1", "keywords": "@k", "sent_time": "10:00", "score": 1}
    out = digest.build_digest_workbook([rec], tmp_path / "d.xlsx", datetime.date(2026, 1, 1))
    ws = openpyxl.load_workbook(out)["Daily digest"]
    for col in (2, 3, 4, 5, 6, 7):
        assert str(ws.cell(row=2, column=col).value).startswith("'"), col


def test_h10_midnight_crossing_window():
    # end 23:00, 90 min -> until 00:29 next day
    assert digest.is_end_of_day_run(datetime.datetime(2026, 1, 2, 0, 15, tzinfo=IST), end_hour_ist=23) is True
    assert digest.is_end_of_day_run(datetime.datetime(2026, 1, 2, 0, 30, tzinfo=IST), end_hour_ist=23) is False


def test_h11_naive_now_is_utc():
    assert digest.is_end_of_day_run(datetime.datetime(2026, 1, 1, 16, 30)) is True   # 22:00 IST
    assert digest.is_end_of_day_run(datetime.datetime(2026, 1, 1, 16, 29)) is False  # 21:59 IST


def test_h12_unicode_round_trip_and_utf8(tmp_path):
    p = tmp_path / "s.jsonl"
    j = job(company="Zürich Sec"); j.location_note = "remote · global"
    digest.record_sent(p, [j], datetime.datetime(2026, 1, 1, 10, tzinfo=IST))
    assert "·" in p.read_bytes().decode("utf-8")
    assert digest.load_day(p, datetime.date(2026, 1, 1))[0]["company"] == "Zürich Sec"


def test_h13_empty_digest_autofilter_and_message(tmp_path):
    out = digest.build_digest_workbook([], tmp_path / "d.xlsx", datetime.date(2026, 2, 3))
    ws = openpyxl.load_workbook(out)["Daily digest"]
    assert ws.cell(row=2, column=2).value == "No jobs were sent on 2026-02-03"
    assert ws.freeze_panes == "A2"


def test_h14_prune_then_load_consistent(tmp_path):
    p = tmp_path / "s.jsonl"
    for d in (1, 20, 40):
        digest.record_sent(p, [job(title=f"T{d}")], datetime.datetime(2026, 1, 1, 10, tzinfo=IST) + datetime.timedelta(days=d))
    removed = digest.prune_log(p, datetime.date(2026, 2, 15), keep_days=30)   # cutoff 2026-01-16
    assert removed == 1
    assert len([l for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]) == 2
