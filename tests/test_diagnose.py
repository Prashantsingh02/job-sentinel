import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import scripts.workday_diagnose as D  # noqa: E402


def test_boards_lists_workday_only():
    b = D.boards()
    assert b and all(h.endswith((".myworkdayjobs.com", ".myworkdaysite.com")) for _, h, _ in b)
    # boards whose tenant is not the host's first part keep their tenant (Magna on wd3.myworkdaysite.com)
    assert D.TENANTS.get("Magna") == "magna"
    assert len({n for n, _, _ in b}) == len(b)


def test_india_facet_found_flat_and_nested():
    flat = {"facets": [{"facetParameter": "locationCountry",
                        "values": [{"descriptor": "United States", "id": "us1", "count": 90},
                                   {"descriptor": "India", "id": "in1", "count": 12}]}]}
    nested = {"facets": [{"facetParameter": "locationMainGroup",
                          "values": [{"descriptor": "Country", "values": [{"descriptor": "India", "id": "in2", "count": 3}]}]}]}
    assert D.india_facet(flat) == "locationCountry=in1 (12 jobs)"
    assert D.india_facet(nested) == "locationMainGroup=in2 (3 jobs)"
    assert D.india_facet({}) == "-"
