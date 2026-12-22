"""Owner, 2026-12-22: the Telegram secrets file now lives in X:\\job-sentinel-secrets\\ (X:\\job-sentinel-private\\
holds his Oracle SSH keys). run_on_pc.bat must look there first; the old places stay as fallbacks."""
import re
from pathlib import Path

BAT = Path(__file__).resolve().parent.parent / "scripts" / "pc" / "run_on_pc.bat"


def _search_list(text):
    m = re.search(r'^for %%P in \((.*?)\) do if not defined SECRETS', text, re.M)
    assert m, "secrets search loop not found"
    return re.findall(r'"([^"]+)"', m.group(1))


def test_new_folder_is_searched_first():
    places = _search_list(BAT.read_text("utf-8"))
    assert places[0] == r"%~d0\job-sentinel-secrets\job-sentinel-secrets.txt"
    assert r"%~d0\job-sentinel-private\job-sentinel-secrets.txt" in places[1:]   # old place still accepted


def test_missing_file_message_points_to_new_folder():
    text = BAT.read_text("utf-8")
    assert r"Put it in %~d0\job-sentinel-secrets" in text
    assert r"Put it in %~d0\job-sentinel-private" not in text


def test_bat_keeps_windows_line_endings():
    raw = BAT.read_bytes()
    assert raw.count(b"\n") == raw.count(b"\r\n")
