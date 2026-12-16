"""Service plan rendering: turns a gate pack into fix procedures and a full written plan.

The pack is the source of truth. This module only formats what the pack says:
terminal text at the end of a flow, and `spw plan`'s markdown document.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from spw import DEFAULT_DB_PATH, KB_PATH
from spw.gates.pack import TERMINAL_RE, Pack

OUTCOME_WORD = {"YES": "Yes", "NO": "No", "PASS": "Pass", "FAIL": "Fail", "LOW": "Low", "HIGH": "High"}


def format_hours(hours: list[float] | None) -> str:
    if not hours:
        return ""
    lo, hi = hours
    if hi <= 1.5:
        return f"about {round(lo * 60)}–{round(hi * 60)} minutes"
    return f"about {lo:g}–{hi:g} hours"


def procedure_text(pack: Pack, code: str) -> str:
    """Plain-text fix procedure for a terminal (empty if the pack has none). Used at the end of a flow."""
    proc = pack.procedure(code)
    if not proc:
        return ""
    lines = [proc["title"]]
    if proc.get("parts"):
        lines.append("Parts: " + "; ".join(proc["parts"]))
    if proc.get("tools"):
        lines.append("Tools: " + "; ".join(proc["tools"]))
    lines += [f"{i}. {step}" for i, step in enumerate(proc["steps"], 1)]
    if proc.get("labor_hours"):
        lines.append("Time: " + format_hours(proc["labor_hours"]))
    if pack.verify:
        lines.append("After the fix:")
        lines += [f"{i}. {step}" for i, step in enumerate(pack.verify, 1)]
    return "\n".join(lines)


def prep_text(pack: Pack) -> str:
    """Plain-text preparation shown before the first step of an interactive flow (empty if none)."""
    prep = pack.prep
    if not prep:
        return ""
    lines = [prep.get("title", "Before You Start") + ":"]
    if prep.get("tools"):
        lines.append("Tools: " + "; ".join(prep["tools"]))
    lines += [f"{i}. {step}" for i, step in enumerate(prep["steps"], 1)]
    return "\n".join(lines)


def plan_order(pack: Pack) -> list[str]:
    """Gate ids in walk order from the start gate (breadth first), not JSON array order."""
    order: list[str] = []
    queue = [pack.start]
    while queue:
        gid = queue.pop(0)
        if gid in order or gid not in pack.gates:
            continue
        order.append(gid)
        queue += [t for t in pack.gates[gid]["next"].values() if t in pack.gates]
    return order + [g for g in pack.order if g not in order]


def _criteria(gate: dict[str, Any], vehicle: str, kb_path: str | Path) -> list[str]:
    """Decision criteria for a numeric gate: what to measure, the cited spec (or UNVERIFIED), what each branch means."""
    from spw.extract import parse_vehicle
    from spw.gates.engine import COND_LABEL
    from spw.specs import Vehicle, resolve

    veh = parse_vehicle(vehicle) if vehicle else None
    res = resolve(gate, Vehicle(*veh) if veh else Vehicle(), kb_path)
    what = f"**Measure:** {gate.get('quantity', gate['title'])} in {gate['unit']}, {COND_LABEL[gate['condition']]}."
    if res.usable:
        spec = f"**Spec:** {res.spec.describe()}"  # type: ignore[union-attr]
    elif res.status == "CONFLICT":
        spec = "**Spec:** CONFLICT — sources disagree: " + "; ".join(c.describe() for c in res.candidates)
    else:
        spec = "**Spec:** UNVERIFIED — no cited spec. Get it from your vehicle's manual before choosing a branch."
    if gate["type"] == "threshold":
        rule = f"Pass means the reading is {gate['op']} the spec; anything else is Fail."
    else:
        rule = "Low means below the spec range, Pass means inside it, High means above it."
    return [what, "", spec, "", rule, ""]


def terminal_full_text(pack: Pack, code: str) -> str:
    base = pack.terminal_text(code)
    proc = procedure_text(pack, code)
    return f"{base}\n\n{proc}" if proc else base


def _target_label(pack: Pack, target: str, order: list[str]) -> str:
    m = TERMINAL_RE.match(target)
    if m:
        proc = pack.procedure(m.group(1))
        return f"go to {_bracket(proc['title'])}" if proc else f"stop: {pack.terminal_text(m.group(1))}"
    return f"go to step {order.index(target) + 1}"


def _bracket(title: str) -> str:
    return title if title.startswith("[") else f"[{title}]"


def _first_sentence(text: str) -> str:
    m = re.match(r"(.+?[.!?])(\s|$)", text)
    return m.group(1) if m else text


def _mermaid_label(text: str) -> str:
    return text.replace('"', "'")


def plan_mermaid(pack: Pack) -> str:
    """Diagnosis flowchart drawn from the gate graph itself, so the picture can't drift from the steps."""
    order = plan_order(pack)
    lines = ["flowchart TD"]
    terminals: dict[str, str] = {}
    for n, gid in enumerate(order, 1):
        lines.append(f'    S{n}["Step {n}: {_mermaid_label(pack.gates[gid]["title"])}"]')
    for n, gid in enumerate(order, 1):
        for outcome, target in pack.gates[gid]["next"].items():
            m = TERMINAL_RE.match(target)
            if m:
                code = m.group(1)
                if code not in terminals:
                    node = f"T_{code}"
                    proc = pack.procedure(code)
                    label = proc["title"] if proc else "Stop: " + _first_sentence(pack.terminal_text(code))
                    shape = f'(["{_mermaid_label(label)}"])' if proc else f'["{_mermaid_label(label)}"]'
                    terminals[code] = node
                    lines.append(f"    {node}{shape}")
                dest = terminals[code]
            else:
                dest = f"S{order.index(target) + 1}"
            lines.append(f"    S{n} -->|{OUTCOME_WORD.get(outcome, outcome)}| {dest}")
    return "\n".join(lines)


def _terminal_sources(pack: Pack, order: list[str]) -> dict[str, list[int]]:
    """Which step numbers lead to each terminal code."""
    sources: dict[str, list[int]] = {}
    for n, gid in enumerate(order, 1):
        for target in pack.gates[gid]["next"].values():
            m = TERMINAL_RE.match(target)
            if m:
                sources.setdefault(m.group(1), []).append(n)
    return sources


def plan_markdown(
    pack: Pack, vehicle: str = "", kb_path: str | Path = KB_PATH, db_path: str | Path = DEFAULT_DB_PATH
) -> str:
    """The whole service plan for a pack as one markdown document."""
    from spw.donors import donor_markdown, pool_for_vehicle

    pool = pool_for_vehicle(vehicle, db_path) if vehicle else None
    out: list[str] = [f"# {_bracket('Service Plan — ' + pack.data.get('title', pack.id))}", ""]
    meta = [f"**Pack:** `{pack.id}`"]
    if vehicle:
        meta.insert(0, f"**Vehicle:** {vehicle}")
    out += ["  \n".join(meta), ""]
    order = plan_order(pack)
    out += ["Start at step one and follow the arrow under each step to the next one. "
            "Every step ends at a fix or at another step, so you only repair the part that actually failed.", ""]

    prep: dict[str, Any] | None = pack.prep
    if prep:
        out += [f"## {_bracket(prep.get('title', 'Before You Start'))}", ""]
        if prep.get("tools"):
            out += ["**Tools:**", ""] + [f"- {t}" for t in prep["tools"]] + [""]
        out += [f"{i}. {s}" for i, s in enumerate(prep["steps"], 1)] + [""]

    out += [f"## {_bracket('Diagnosis Flowchart')}", "",
            "The same steps as below, drawn from the step graph. Follow the arrows; every path ends at a fix or a stop.", "",
            "```mermaid", plan_mermaid(pack), "```", ""]

    out += [f"## {_bracket('Diagnosis')}", ""]
    for n, gid in enumerate(order, 1):
        g = pack.gates[gid]
        out += [f"### {_bracket(f'Step {n} — ' + g['title'])}", "", g["instruction"], ""]
        if g["type"] != "boolean":
            out += _criteria(g, vehicle, kb_path)
        if g.get("risk"):
            out += [f"**Risk:** {g['risk']}", ""]
        out += [f"**Safeguard:** {g['safeguard']}", ""]
        out += [f"- **{OUTCOME_WORD.get(o, o)}** → {_target_label(pack, t, order)}" for o, t in g["next"].items()] + [""]

    codes = [c for c in pack.data.get("terminals", {}) if pack.procedure(c)]
    if codes:
        out += [f"## {_bracket('Fixes')}", ""]
        for code in codes:
            proc = pack.procedure(code)
            assert proc is not None
            out += [f"### {_bracket(proc['title'])}", "", pack.terminal_text(code), ""]
            if proc.get("parts"):
                out += ["**Parts:**", ""] + [f"- {p}" for p in proc["parts"]] + [""]
            out += donor_markdown(proc.get("donors", []), pool)
            if proc.get("tools"):
                out += ["**Tools:**", ""] + [f"- {t}" for t in proc["tools"]] + [""]
            out += [f"{i}. {s}" for i, s in enumerate(proc["steps"], 1)] + [""]
            if proc.get("labor_hours"):
                out += [f"**Time:** {format_hours(proc['labor_hours'])}", ""]

    others = [c for c in pack.data.get("terminals", {}) if not pack.procedure(c)]
    if others:
        out += [f"## {_bracket('Other Outcomes')}", ""]
        sources = _terminal_sources(pack, order)
        for c in others:
            steps = sources.get(c, [])
            where = ("From step " + ", ".join(str(n) for n in steps) + ": ") if steps else ""
            out.append(f"- {where}{_first_sentence(pack.terminal_text(c))}")
        out.append("")

    if pack.verify:
        out += [f"## {_bracket('After Any Fix')}", ""]
        out += [f"{i}. {s}" for i, s in enumerate(pack.verify, 1)] + [""]

    if pack.facts:
        out += [f"## {_bracket('Sources')}", "",
                "Every number in the steps comes from one of these sources. Repair times are rough DIY estimates, not cited. Check each number against your own vehicle before relying on it.", ""]
        seen: set[str] = set()
        for fact in pack.facts.values():
            line = f"- **{fact['cite']}**: {fact['url']}"
            if line not in seen:
                seen.add(line)
                out.append(line)
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def write_plan(pack: Pack, out_dir: str | Path, vehicle: str = "", db_path: str | Path = DEFAULT_DB_PATH) -> Path:
    name = pack.id + (f"__{slug(vehicle)}" if vehicle else "") + ".md"
    path = Path(out_dir) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(plan_markdown(pack, vehicle, db_path=db_path), encoding="utf-8")
    return path
