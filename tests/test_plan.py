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
    # DTCs yes, follows boost yes, intake fine (no), leak found yes, coupler yes
    st = walk_to(pack, [True, True, False, True, True])
    assert st.kind == "TERMINAL" and st.terminal == "FIX_COUPLER"
    assert st.text.startswith(pack.terminal_text("FIX_COUPLER"))
    for step in pack.procedure("FIX_COUPLER")["steps"]:
        assert step in st.text
    assert "After the fix:" in st.text and pack.verify[0] in st.text


def test_terminal_without_procedure_is_unchanged():
    pack = load_pack(PACK_PATH)
    assert terminal_full_text(pack, "NOT_BOOST") == pack.terminal_text("NOT_BOOST")
    assert procedure_text(pack, "NOT_BOOST") == ""


def rendered_pack_file(tmp_path: Path) -> Path:
    """The pack as the web build embeds it: facts already rendered."""
    path = tmp_path / "pack.json"
    path.write_text(json.dumps(load_pack(PACK_PATH).data))
    return path


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_js_terminal_text_matches_python(tmp_path):
    pack = load_pack(PACK_PATH)
    script = (
        "const G=require(process.argv[1]);const p=require(process.argv[2]);"
        "process.stdout.write(JSON.stringify(Object.keys(p.terminals).map(c=>G.terminalText(p,c))));"
    )
    out = subprocess.run(
        ["node", "-e", script, str(REPO / "web" / "gates.js"), str(rendered_pack_file(tmp_path))],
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
    assert "### [Step 1 — All codes recorded]" in md


def test_numeric_gates_show_criteria_or_unverified(tmp_path):
    pack = load_pack(REPO / "packs" / "no_start_crank.json")
    md = plan_markdown(pack, kb_path=tmp_path / "none.db")
    assert md.count("UNVERIFIED") == 3
    assert "**Measure:** battery voltage in V, cranking." in md
    assert "Pass means the reading is >= the spec" in md


def test_fix_procedures_depressurize_first_and_verify_restores():
    pack = load_pack(PACK_PATH)
    for code in pack.data["procedures"]:
        if code != "FIX_INTAKE":  # found before any pressure test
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
def test_js_prep_text_matches_python(tmp_path):
    from spw.gates.plan import prep_text

    script = "const G=require(process.argv[1]);process.stdout.write(JSON.stringify(G.prepText(require(process.argv[2]))));"
    out = subprocess.run(["node", "-e", script, str(REPO / "web" / "gates.js"), str(rendered_pack_file(tmp_path))],
                         capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == prep_text(load_pack(PACK_PATH))


# --- cited facts: the one way a number gets into pack prose ---------------------------------

def test_cited_fact_renders_with_its_source():
    pack = load_pack(PACK_PATH)
    instr = pack.gates["LEAKTEST"]["instruction"]
    assert "{fact:" not in instr
    assert "at least 5 psi, and never more than the boost your turbo makes [The Drive, boost leak test guide]" in instr
    dv = procedure_text(pack, "FIX_DV")
    assert "7 Nm [DAP, 2.0T diverter valve DIY; 2.0T FSI/TSI with the factory K03 turbo]" in dv
    assert "06H145710D [ECS Tuning" in dv


@pytest.mark.parametrize(
    ("mutate", "needle"),
    [
        (lambda d: d["gates"][0].update(instruction="Hold for 5 seconds."), "digits in instruction"),
        (lambda d: d["gates"][0].update(instruction="Hold for {fact:nope}."), "unknown fact {fact:nope}"),
        (lambda d: d["facts"]["dv_torque"].pop("url"), "needs a source url"),
        (lambda d: d["facts"]["dv_torque"].update(cite=""), "missing cite"),
        (lambda d: d["facts"].update(spare={"text": "1", "cite": "x", "url": "https://x.y"}), "fact spare: never used"),
        (lambda d: d["facts"]["dv_torque"].update(url="file:///etc/passwd"), "needs a source url"),
        (lambda d: d["facts"]["dv_torque"].update(url="https://"), "needs a source url"),
        (lambda d: d["facts"]["dv_torque"].update(url="http:///missing-host"), "needs a source url"),
        (lambda d: d.update(title="Pressure {fact:nope}"), "unknown fact {fact:nope}"),
    ],
)
def test_fact_integrity(mutate, needle):
    data = copy.deepcopy(raw())
    mutate(data)
    assert any(needle in p for p in check_pack(data)), check_pack(data)


def test_uncited_numbers_still_rejected_everywhere():
    data = copy.deepcopy(raw())
    data["procedures"]["FIX_DV"]["steps"].append("Torque to 7 Nm.")
    assert any("digits in text" in p for p in check_pack(data))


def test_plan_lists_sources():
    md = plan_markdown(load_pack(PACK_PATH))
    assert "## [Sources]" in md
    assert "https://www.thedrive.com/guides-and-gear/how-to-perform-a-boost-leak-test" in md
    assert md.count("**DAP, 2.0T diverter valve DIY**") == 1


@pytest.mark.parametrize("field", ["tools", "steps"])
def test_malformed_lists_report_instead_of_crashing(field):
    data = copy.deepcopy(raw())
    data["prep"][field] = 7
    data["procedures"]["FIX_DV"]["parts"] = 7
    data["verify"] = 7
    problems = check_pack(data)
    assert any("list of non-empty strings" in p for p in problems), problems


def test_fact_used_only_in_pack_title_counts_as_used():
    data = copy.deepcopy(raw())
    data["title"] = "Hiss under boost, test to {fact:leak_test_pressure}"
    assert not any("leak_test_pressure: never used" in p for p in check_pack(data))


def test_bubble_checks_hold_test_pressure_and_respect_manual():
    pack = load_pack(PACK_PATH)
    assert pack.gates["COUPLER"]["instruction"].startswith("Reconnect the air source and hold the system at your test pressure")
    for gid in ("CHARGEPIPE", "DV", "INTERCOOLER"):
        assert pack.gates[gid]["instruction"].startswith("With the system still held at test pressure")
    assert "unless your service manual says otherwise" in pack.gates["LEAKTEST"]["instruction"]
    assert "service manual's test pressure" in pack.gates["LEAKTEST"]["safeguard"]


def test_intake_side_is_checked_before_the_pressure_test():
    pack = load_pack(PACK_PATH)
    assert pack.gates["BOOST_ONLY"]["next"]["YES"] == "INTAKE"
    assert pack.gates["INTAKE"]["next"] == {"YES": "TERMINAL-FIX_INTAKE", "NO": "LEAKTEST"}
    st = walk_to(pack, [True, True, True])  # DTCs, follows boost, intake open
    assert st.terminal == "FIX_INTAKE"
    assert "compressor wheel" in st.text and "Release the leak-tester pressure" not in st.text


def test_flowchart_is_drawn_from_the_gate_graph():
    from spw.gates.plan import plan_mermaid

    pack = load_pack(PACK_PATH)
    chart = plan_mermaid(pack)
    edges = sum(len(g["next"]) for g in pack.gates.values())
    assert chart.count("-->") == edges
    assert 'S4 -->|No| T_NO_LEAK_FOUND' in chart  # failed pressure test stops; it does not go on to the charge pipe
    assert "```mermaid" in plan_markdown(pack)


def test_other_outcomes_name_the_step_they_come_from():
    md = plan_markdown(load_pack(PACK_PATH))
    section = md.split("## [Other Outcomes]")[1].split("## [")[0]
    assert "- From step 1: DTCs not captured yet." in section
    assert "Check for an exhaust leak" not in section  # full stop text lives at the step, not repeated here


def test_dtc_step_does_not_tie_lean_codes_to_a_boost_leak():
    instr = load_pack(PACK_PATH).gates["DTCS"]["instruction"]
    assert "Underboost codes back up a boost leak" in instr and "lean codes point more toward a vacuum or PCV leak" in instr
