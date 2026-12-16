from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Any

from spw import DEFAULT_DB_PATH
from spw.parse import ensure_schema

BADGE_RE = re.compile(r"(\d{3})")
LOOKUP_RE = re.compile(r"^(?P<year>\d{4})\s+(?P<make>\S+)\s+(?P<model>.+)$")
# "Also S4", "Also M3. Old body", "Also S4(AWD)" in EDC remarks: a sibling model sold on the same body.
ALSO_RE = re.compile(r"^\s*Also\s+(?!sold as\b|see\b)(?P<models>[^.(]+)", re.IGNORECASE)
# Engine codes in membership notes: "2.0T FSI (BPG/BWT)", "GLI / 2.0T only (BPY)".
CODES_RE = re.compile(r"\(([A-Z0-9]{3,4}(?:/[A-Z0-9]{3,4})*)\)")


def also_models(remarks: str | None) -> list[str]:
    """Sibling models an EDC remark names ('Also S4' -> ['S4']). These share the body, not the engine."""
    m = ALSO_RE.match(remarks or "")
    if not m:
        return []
    return [name.strip() for name in re.split(r",|&|\band\b", m.group("models")) if name.strip()]


def engine_codes(note: str | None) -> set[str]:
    """Engine codes written in a membership note, e.g. {'BPG', 'BWT'}. Empty when the note names none."""
    codes: set[str] = set()
    for group in CODES_RE.findall(note or ""):
        codes.update(c for c in group.split("/") if re.search(r"[A-Z]", c))
    return codes


def code_match(donor: set[str], yours: set[str]) -> bool | None:
    """True if the donor shares an engine code with your car, False if both are known and differ, None if unknown."""
    if not donor or not yours:
        return None
    return bool(donor & yours)


def model_matches(user_model: str, row_model: str) -> bool:
    left = user_model.strip().casefold()
    right = row_model.strip().casefold()
    if not left or not right:
        return False
    if left in right or right in left:
        return True
    badge_match = BADGE_RE.search(left)
    if not badge_match:
        return False
    badge = badge_match.group(1)
    tokens = [token.strip().casefold() for token in re.split(r"[,/]", right) if token.strip()]
    if any(token.startswith(badge) for token in tokens):
        return True
    return right == f"{badge[0]}-series"


def parse_lookup_query(query: str) -> tuple[str, str, int]:
    match = LOOKUP_RE.match(query.strip())
    if not match:
        raise ValueError("lookup query must look like '2008 BMW 528i'")
    return match.group("make"), match.group("model"), int(match.group("year"))


def _matched_rows(conn: sqlite3.Connection, make: str, model: str, year: int) -> tuple[list[sqlite3.Row], set[int]]:
    """Vehicle rows for the query, and which of them matched only through an 'Also <model>' remark."""
    candidates = list(
        conn.execute(
            """
            SELECT *
            FROM vehicles
            WHERE lower(make) = lower(?) AND ? BETWEEN year_start AND year_end
            ORDER BY id
            """,
            (make, year),
        )
    )
    matched = [row for row in candidates if model_matches(model, row["model"])]
    via_alias = [
        row for row in candidates
        if row not in matched and any(model_matches(model, alias) for alias in also_models(row["remarks"]))
    ]
    return matched + via_alias, {row["id"] for row in via_alias}


def _donor(row: sqlite3.Row, model: str, yours: set[str], note: str | None = None) -> dict[str, Any]:
    note = row["note"] if note is None else note
    codes = engine_codes(note)
    return {
        "make": row["make"],
        "model": model,
        "styles": row["styles"],
        "year_start": row["year_start"],
        "year_end": row["year_end"],
        "cluster_id": row["cluster_id"],
        "confidence": row["confidence"],
        "note": note or "",
        "engine_codes": sorted(codes),
        "code_match": code_match(codes, yours),
    }


def donor_pool(make: str, model: str, year: int, db_path: str | Path = DEFAULT_DB_PATH) -> dict[str, Any]:
    """Cars that share a cluster with the query vehicle.

    structural: same body (EDC cluster), plus sibling models EDC names in an 'Also X' remark.
    engine_family: same engine family or platform; each row says whether its engine code matches yours.
    matched: the query vehicle's own rows (other body styles of the same car are donors too).
    """
    db_file = Path(db_path)
    empty: dict[str, Any] = {"structural": [], "engine_family": [], "matched": [], "your_codes": []}
    with sqlite3.connect(db_file) as conn:
        ensure_schema(conn)
        conn.row_factory = sqlite3.Row
        matched, alias_ids = _matched_rows(conn, make, model, year)
        matched_ids = [row["id"] for row in matched]
        if not matched_ids:
            return {"input": {"make": make, "model": model, "year": year}, **empty}
        id_marks = ",".join("?" for _ in matched_ids)
        own = list(
            conn.execute(
                f"""
                SELECT v.*, m.cluster_id, m.confidence, m.note, c.type
                FROM membership m
                JOIN vehicles v ON v.id = m.vehicle_id
                JOIN clusters c ON c.cluster_id = m.cluster_id
                WHERE v.id IN ({id_marks})
                ORDER BY v.id, c.type, m.cluster_id
                """,
                tuple(matched_ids),
            )
        )
        # An 'Also' model shares the body only: drop the base model's engine clusters for it.
        own = [row for row in own if not (row["id"] in alias_ids and row["type"] != "structural")]
        yours: set[str] = set()
        for row in own:
            if row["type"] != "structural":
                yours |= engine_codes(row["note"])
        cluster_ids = sorted({row["cluster_id"] for row in own})
        result: dict[str, list[dict[str, Any]]] = {"structural": [], "engine_family": [], "matched": []}
        seen: dict[str, set[tuple[str, str, str]]] = {k: set() for k in result}

        def add(bucket: str, entry: dict[str, Any]) -> None:
            key = (entry["make"].casefold(), entry["model"].casefold(), entry["note"].casefold())
            if bucket == "matched":  # your own car: keep each body style and year range
                key += (entry["styles"], entry["year_start"], entry["year_end"])
            if key not in seen[bucket]:
                seen[bucket].add(key)
                result[bucket].append(entry)

        for row in own:
            if row["id"] in alias_ids:
                # Asked for the 'Also' model (say S4): the base model on that body is a structural sibling.
                if row["type"] == "structural":
                    add("structural", _donor(row, row["model"], yours))
                continue
            if row["type"] == "structural":
                for alias in also_models(row["remarks"]):
                    if not model_matches(model, alias):
                        add("structural", _donor(row, alias, yours, note=f"EDC remark: Also {alias}"))
            else:
                add("matched", _donor(row, row["model"], yours))
        if not cluster_ids:
            return {"input": {"make": make, "model": model, "year": year}, **result, "your_codes": sorted(yours)}
        rows = list(
            conn.execute(
                f"""
                SELECT v.make, v.model, v.styles, v.year_start, v.year_end, v.remarks,
                       m.cluster_id, m.confidence, m.note, c.type
                FROM membership m
                JOIN vehicles v ON v.id = m.vehicle_id
                JOIN clusters c ON c.cluster_id = m.cluster_id
                WHERE m.cluster_id IN ({",".join("?" for _ in cluster_ids)})
                  AND v.id NOT IN ({id_marks})
                ORDER BY c.type, m.cluster_id, lower(v.make), lower(v.model), v.year_start
                """,
                tuple(cluster_ids) + tuple(matched_ids),
            )
        )
        for row in rows:
            bucket = "structural" if row["type"] == "structural" else "engine_family"
            add(bucket, _donor(row, row["model"], yours))
            if bucket == "structural":
                for alias in also_models(row["remarks"]):
                    add("structural", _donor(row, alias, yours, note=f"EDC remark: Also {alias}"))
    return {"input": {"make": make, "model": model, "year": year}, **result, "your_codes": sorted(yours)}


def format_donor_pool(result: dict[str, Any]) -> str:
    lines = [
        f'Lookup: {result["input"]["year"]} {result["input"]["make"]} {result["input"]["model"]}',
        '',
    ]
    for title, key in (("Structural siblings", "structural"), ("Engine family", "engine_family")):
        lines.append(f"{title}:")
        rows = result[key]
        if not rows:
            lines.append("  (none)")
        for row in rows:
            note = f" — {row['note']}" if row["note"] else ""
            if row.get("code_match") is False:
                note += f" [different engine code: {'/'.join(row['engine_codes'])} vs your {'/'.join(result['your_codes'])}]"
            lines.append(
                f"  - {row['make']} {row['model']} {row['styles']} {row['year_start']}-{row['year_end']} "
                f"[{row['confidence'].upper()}]{note}"
            )
        lines.append("")
    return "\n".join(lines).strip() + "\n"
