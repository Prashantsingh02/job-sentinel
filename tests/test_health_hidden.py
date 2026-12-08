"""Claude's hidden tests for TASK-002 (written to the spec)."""
import copy, datetime, json
from zoneinfo import ZoneInfo
from src import health

IST = ZoneInfo("Asia/Kolkata")
T = datetime.datetime(2026, 3, 10, 12, 0, tzinfo=IST)
KEYS = {"consecutive_failures", "consecutive_zero", "last_count", "last_ok", "last_error", "last_alerted"}


def test_h1_aware_non_ist_run_at():
    s = {}
    health.record_run(s, {"A": (3, "")}, ["A"], datetime.datetime(2026, 7, 1, 15, 0, tzinfo=ZoneInfo("America/New_York")))
    assert s["A"]["last_ok"] == "2026-07-02 00:30"


def test_h2_results_not_mutated():
    r = {"A": (0, "x"), "B": (2, "")}
    before = copy.deepcopy(r)
    health.record_run({}, r, ["A", "B"], T)
    assert r == before


def test_h3_error_keeps_last_count_and_zero_counter():
    s = {}
    health.record_run(s, {"A": (0, "")}, ["A"], T)
    health.record_run(s, {"A": (0, "")}, ["A"], T)
    health.record_run(s, {"A": (0, "HTTP 404")}, ["A"], T)
    assert s["A"]["consecutive_zero"] == 2 and s["A"]["last_count"] == 0 and s["A"]["consecutive_failures"] == 1


def test_h4_positive_after_zeros_resets():
    s = {}
    for _ in range(4):
        health.record_run(s, {"A": (0, "")}, ["A"], T)
    health.record_run(s, {"A": (7, "")}, ["A"], T)
    assert s["A"]["consecutive_zero"] == 0 and s["A"]["last_count"] == 7 and s["A"]["last_ok"] == "2026-03-10 12:00"


def test_h5_file_format_pretty_sorted_and_exact_keys(tmp_path):
    p = tmp_path / "h.json"
    s = health.record_run({}, {"B": (1, ""), "A": (0, "e")}, ["A", "B"], T)
    health.save_state(p, s)
    txt = p.read_text(encoding="utf-8")
    assert txt.index('"A"') < txt.index('"B"') and '\n  "A": {' in txt
    data = json.loads(txt)
    assert all(set(v) == KEYS for v in data.values())


def test_h6_thresholds_exact_boundaries():
    s = {"F2": {"consecutive_failures": 2}, "F3": {"consecutive_failures": 3},
         "Z5": {"consecutive_zero": 5}, "Z6": {"consecutive_zero": 6}}
    s = {k: {**{"consecutive_failures": 0, "consecutive_zero": 0, "last_count": None, "last_ok": None,
                "last_error": "", "last_alerted": None}, **v} for k, v in s.items()}
    names = [i["company"] for i in health.problems(s)]
    assert names == ["F3", "Z6"]


def test_h7_due_for_alert_keeps_order():
    s = {c: {"last_alerted": None} for c in "CBA"}
    items = [{"company": c} for c in "CBA"]
    assert [i["company"] for i in health.due_for_alert(s, items, datetime.date(2026, 1, 1))] == ["C", "B", "A"]


def test_h8_max_len_never_exceeded():
    items = [{"company": f"Company {i}", "kind": "failing" if i % 2 else "empty", "runs": 3,
              "last_error": "boom " * 10, "last_ok": None} for i in range(50)]
    for n in (30, 120, 200, 777, 4000):
        assert len(health.format_health_message(items, max_len=n)) <= n


def test_h9_last_ok_escaped_and_exact_lines():
    items = [{"company": "A&B", "kind": "failing", "runs": 3, "last_error": "<503>", "last_ok": None},
             {"company": "C", "kind": "empty", "runs": 6, "last_error": "", "last_ok": "<x>"}]
    lines = health.format_health_message(items).split("\n")
    assert lines[0] == "⚠️ <b>Job Sentinel health check</b>"
    assert lines[1] == "❌ <b>A&amp;B</b>: failed 3 runs in a row. Last error: &lt;503&gt;"
    assert lines[2] == "🔇 <b>C</b>: 0 postings for 6 runs in a row (last postings seen: &lt;x&gt;)"
    assert lines[3] == "Check config/companies.yaml or run scripts/validate_companies.py"


def test_h10_error_of_exactly_200_not_truncated():
    msg = health.format_health_message([{"company": "A", "kind": "failing", "runs": 3,
                                         "last_error": "x" * 200, "last_ok": None}])
    assert "x" * 200 in msg and "…" not in msg


def test_h11_corrupt_then_save_recovers(tmp_path):
    p = tmp_path / "h.json"
    p.write_text("{oops", encoding="utf-8")
    s = health.load_state(p)
    health.record_run(s, {"A": (1, "")}, ["A"], T)
    health.save_state(p, s)
    assert health.load_state(p)["A"]["last_count"] == 1


def test_h12_wrong_type_counter_does_not_crash():
    # Not in the original spec; added with Claude's hardening patch.
    s = {"A": {"consecutive_failures": "3", "consecutive_zero": None}}
    health.record_run(s, {"A": (0, "err")}, ["A"], T)
    assert s["A"]["consecutive_failures"] == 4 and s["A"]["consecutive_zero"] == 0
