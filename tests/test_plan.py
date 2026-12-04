"""Service plans: procedure fields in packs, end-of-flow fix text (Python + JS), and `spw plan`."""

from __future__ import annotations

import copy
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from spw.cli import main
from spw.gates.engine import Engine, Reading
from spw.gates.pack import Pack, check_pack, load_pack
from spw.gates.plan import plan_markdown, procedure_text, terminal_full_text

REPO = Path(__file__).resolve().parent.parent
PACK_PATH = REPO / "packs" / "boost_leak_hiss.json"


def raw() -> dict:
    return json.loads(PACK_PATH.read_text())


def test_boost_pack_has_a_procedure_for_every_fix_terminal():
    pack = load_pack(PACK_PATH)
    fixes = [c for c in pack.data["terminals"] if c.startswith("FIX_")]
    assert fixes and all(pack.procedure(c) for c in fixes)
    assert pack.prep and pack.verify


@pytest.mark.parametrize(
    ("mutate", "needle"),
    [
        (lambda d: d["procedures"]["FIX_DV"]["steps"].append("Torque to 8 Nm."), "digits in text"),
        (lambda d: d["procedures"].update(NOPE={"title": "x", "steps": ["y"]}), "no such terminal"),
        (lambda d: d["procedures"]["FIX_DV"].update(steps=[]), "at least one"),
        (lambda d: d["procedures"]["FIX_DV"].update(labor_hours=[2, 1]), "labor_hours"),
        (lambda d: d["procedures"]["FIX_DV"].update(title=""), "missing title"),
        (lambda d: d["prep"].update(steps="just one string"), "list of non-empty strings"),
        (lambda d: d["verify"].append("Drive 50 miles."), "digits in text"),
    ],
)
def test_service_plan_integrity(mutate, needle):
    data = copy.deepcopy(raw())
    mutate(data)
    assert any(needle in p for p in check_pack(data)), check_pack(data)


def walk_to(pack: Pack, answers: list[bool]):
    eng = Engine(pack, kb_path=REPO / "nonexistent.db")
    s = eng.new_session()
    eng.complete_intake(s)
    eng.mark_dtcs_captured(s)
    for a in answers:
        eng.record(s, Reading(a))
    return eng.status(s)


def test_flow_end_shows_the_full_fix_procedure():
    pack = load_pack(PACK_PATH)
    # DTCs yes, follows boost yes, leak found yes, coupler yes
    st = walk_to(pack, [True, True, True, True])
    assert st.kind == "TERMINAL" and st.terminal == "FIX_COUPLER"
    assert st.text.startswith(pack.terminal_text("FIX_COUPLER"))
    for step in pack.procedure("FIX_COUPLER")["steps"]:
        assert step in st.text
    assert "After the fix:" in st.text and pack.verify[0] in st.text


def test_terminal_without_procedure_is_unchanged():
    pack = load_pack(PACK_PATH)
    assert terminal_full_text(pack, "NOT_BOOST") == pack.terminal_text("NOT_BOOST")
    assert procedure_text(pack, "NOT_BOOST") == ""


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_js_terminal_text_matches_python():
    pack = load_pack(PACK_PATH)
    script = (
        "const G=require(process.argv[1]);const p=require(process.argv[2]);"
        "process.stdout.write(JSON.stringify(Object.keys(p.terminals).map(c=>G.terminalText(p,c))));"
    )
    out = subprocess.run(
        ["node", "-e", script, str(REPO / "web" / "gates.js"), str(PACK_PATH)],
        capture_output=True, text=True, check=True,
    ).stdout
    assert json.loads(out) == [terminal_full_text(pack, c) for c in pack.data["terminals"]]


def test_plan_markdown_covers_every_gate_and_fix():
    pack = load_pack(PACK_PATH)
    md = plan_markdown(pack, "2007 Audi A4 2.0T quattro (B7)")
    assert md.startswith("# [Service Plan — ")
    assert "**Vehicle:** 2007 Audi A4 2.0T quattro (B7)" in md
    for n, gid in enumerate(pack.order, 1):
        assert f"### [Step {n} — {pack.gates[gid]['title']}]" in md
    for code in pack.data["procedures"]:
        assert f"### [{pack.procedure(code)['title']}]" in md
    assert "## [Before You Start]" in md and "## [After Any Fix]" in md


def test_plan_cli_matches_symptom_and_writes_file(tmp_path, capsys):
    assert main(["plan", "car hisses when accelerating", "--vehicle", "2007 Audi A4", "--dist", str(tmp_path)]) == 0
    path = Path(capsys.readouterr().out.strip())
    assert path.parent == tmp_path and path.name.startswith("boost_leak_hiss__")
    assert "[Fix: Diverter Valve]" in path.read_text()


def test_plan_cli_unknown_pack(capsys):
    assert main(["plan", "squeaky brakes"]) == 1
    assert "no pack matches" in capsys.readouterr().err


def test_null_verify_and_bad_prep_title():
    data = copy.deepcopy(raw())
    data["verify"] = None
    assert check_pack(data) == [] and Pack(data).verify == []
    plan_markdown(Pack(data))  # must not crash
    for title, needle in ((7, "non-empty string"), ("Step 1 prep", "digits in title")):
        bad = copy.deepcopy(raw())
        bad["prep"]["title"] = title
        assert any(needle in p for p in check_pack(bad)), check_pack(bad)


def test_plan_numbers_steps_from_the_start_gate():
    data = copy.deepcopy(raw())
    data["gates"].reverse()  # start gate is now last in the array
    md = plan_markdown(Pack(data))
    assert "### [Step 1 — DTCs captured]" in md


def test_numeric_gates_show_criteria_or_unverified(tmp_path):
    pack = load_pack(REPO / "packs" / "no_start_crank.json")
    md = plan_markdown(pack, kb_path=tmp_path / "none.db")
    assert md.count("UNVERIFIED") == 3
    assert "**Measure:** battery voltage in V, cranking." in md
    assert "Pass means the reading is >= the spec" in md


def test_fix_procedures_depressurize_first_and_verify_restores():
    pack = load_pack(PACK_PATH)
    for code in pack.data["procedures"]:
        assert "Release the leak-tester pressure" in pack.procedure(code)["steps"][0]
    assert "remove the leak tester" in pack.verify[0]


def test_chat_shows_prep_when_flow_starts():
    from spw.chat import ChatSession
    from spw.gates.pack import load_packs
    from spw.gates.plan import prep_text

    session = ChatSession(load_packs(REPO / "packs"), REPO / "nonexistent.db", llm=None, diag_db=None)
    turn = session.turn("2007 audi a4 loud hiss when accelerating")
    assert prep_text(load_pack(PACK_PATH)) in turn.reply


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_js_prep_text_matches_python():
    from spw.gates.plan import prep_text

    script = "const G=require(process.argv[1]);process.stdout.write(JSON.stringify(G.prepText(require(process.argv[2]))));"
    out = subprocess.run(["node", "-e", script, str(REPO / "web" / "gates.js"), str(PACK_PATH)],
                         capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == prep_text(load_pack(PACK_PATH))
