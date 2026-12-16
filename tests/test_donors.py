"""Donor cross-reference: 'Also' remarks, engine-code matching, per-part scopes in packs and plans."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from spw.donors import donor_markdown, pool_for_vehicle, scoped_donors
from spw.gates.pack import check_pack, load_pack
from spw.gates.plan import plan_markdown
from spw.lookup import also_models, code_match, donor_pool, engine_codes
from spw.parse import load_flat_csv

REPO = Path(__file__).resolve().parent.parent
PACK_PATH = REPO / "packs" / "boost_leak_hiss.json"
B7 = "2007 Audi A4 2.0T quattro (B7), 6-speed manual"


@pytest.fixture(scope="module")
def flat_db(tmp_path_factory: pytest.TempPathFactory) -> Path:
    db = tmp_path_factory.mktemp("flat") / "clone_clusters.db"
    load_flat_csv(db_path=db)
    return db


@pytest.mark.parametrize(
    ("remark", "expected"),
    [
        ("Also S4", ["S4"]),
        ("Also M3. Old body", ["M3"]),
        ("Also S4(AWD)", ["S4"]),
        ("Also sold as Dodge", []),
        ("Also see LeSabre", []),
        ("Conv stays on old body", []),
        ("", []),
    ],
)
def test_also_models(remark: str, expected: list[str]) -> None:
    assert also_models(remark) == expected


def test_engine_codes_and_match() -> None:
    assert engine_codes("2.0T FSI (BPG/BWT) — B7 sedan/Avant/Cabrio") == {"BPG", "BWT"}
    assert engine_codes("GLI / 2.0T only (BPY)") == {"BPY"}
    assert engine_codes("3.6 VR6 option") == set()
    assert code_match({"BPY"}, {"BPG", "BWT"}) is False
    assert code_match({"BWT"}, {"BPG", "BWT"}) is True
    assert code_match(set(), {"BPG"}) is None


def test_b7_a4_pool(flat_db: Path) -> None:
    pool = donor_pool("Audi", "A4", 2007, flat_db)
    assert pool["your_codes"] == ["BPG", "BWT"]
    assert any(r["model"] == "S4" for r in pool["structural"])
    engine = {(r["make"], r["model"]): r for r in pool["engine_family"]}
    assert ("Volkswagen", "GTI") in engine  # MkV GTI 2.0T FSI is in the data now
    assert all(r["code_match"] is False for r in engine.values())  # every listed donor is BPY
    # B7 2.0T ended with the 2008 sedan/Avant: a 2010 A4 is not in the 2.0T FSI family.
    assert donor_pool("Audi", "A4", 2010, flat_db)["your_codes"] == []


def test_s4_gets_the_body_but_not_the_a4_engine(flat_db: Path) -> None:
    pool = donor_pool("Audi", "S4", 2007, flat_db)
    assert any(r["model"] == "A4" for r in pool["structural"])
    assert pool["engine_family"] == [] and pool["your_codes"] == []


def test_bpy_rows_stop_at_2008(flat_db: Path) -> None:
    pool = donor_pool("Volkswagen", "Passat", 2010, flat_db)
    assert "BPY" not in pool["your_codes"]


def test_scopes(flat_db: Path) -> None:
    pool = donor_pool("Audi", "A4", 2007, flat_db)
    chassis_engine = scoped_donors(pool, "chassis_engine")
    assert chassis_engine and {r["model"] for r in chassis_engine} == {"A4"}  # S4 is a V8: no charge pipes
    assert any(r["make"] == "Volkswagen" for r in scoped_donors(pool, "engine"))
    assert any(r["model"] == "S4" for r in scoped_donors(pool, "chassis"))
    assert scoped_donors(pool, "generic") == []


def test_donor_markdown_without_vehicle_asks_for_one() -> None:
    lines = donor_markdown([{"part": "Charge pipe", "scope": "chassis_engine"}], None)
    assert any("add a vehicle" in line for line in lines)


def test_plan_lists_donors_and_flags_code_mismatch(flat_db: Path) -> None:
    pack = load_pack(PACK_PATH)
    md = plan_markdown(pack, B7, db_path=flat_db)
    assert md.count("**Donor Cars:**") == len(pack.data["procedures"])
    assert "Diverter valve (same engine family):" in md
    assert "Volkswagen GTI" in md
    assert "Different engine code (BPY vs your BPG/BWT)" in md
    assert "Clamps: not car-specific. Buy new." in md


def test_plan_pool_for_vehicle_parses_free_text(flat_db: Path) -> None:
    pool = pool_for_vehicle(B7, flat_db)
    assert pool is not None and pool["input"] == {"make": "Audi", "model": "A4", "year": 2007}


@pytest.mark.parametrize(
    ("donors", "needle"),
    [
        ([], "non-empty list"),
        ([{"part": "Charge pipe", "scope": "body"}], "scope must be one of"),
        ([{"part": "", "scope": "engine"}], "needs a part name"),
        ([{"part": "Pipe number two", "scope": "engine"}], None),
        ([{"part": "Pipe 2", "scope": "engine"}], "digits in part name"),
    ],
)
def test_pack_donor_validation(donors: list, needle: str | None) -> None:
    data = json.loads(PACK_PATH.read_text())
    data["procedures"]["FIX_CHARGE_PIPE"]["donors"] = donors
    problems = check_pack(data)
    if needle is None:
        assert problems == []
    else:
        assert any(needle in p for p in problems), problems
