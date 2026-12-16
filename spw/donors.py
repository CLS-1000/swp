"""Donor cars per part: which junkyard cars a used part can come from, by the part's donor scope.

A pack tags each fix part with a scope:
  engine          same engine family (diverter valve, sensors on the engine)
  chassis_engine  same body and same engine (intercoolers, charge pipes, intake pipes)
  chassis         same body (trim, panels, suspension)
  generic         not car-specific (clamps, O-rings, filters): buy new
The donor rows come from `spw lookup`'s clusters. Engine codes are compared, not assumed.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from spw import DEFAULT_DB_PATH
from spw.lookup import donor_pool

SCOPE_LABEL = {
    "engine": "same engine family",
    "chassis_engine": "same body and engine",
    "chassis": "same body",
}


def pool_for_vehicle(vehicle: str, db_path: str | Path = DEFAULT_DB_PATH) -> dict[str, Any] | None:
    """Donor pool for a plan's free-text vehicle line ('2007 Audi A4 2.0T quattro (B7)'). None if unparseable."""
    from spw.extract import parse_vehicle

    parsed = parse_vehicle(vehicle) if vehicle else None
    if not parsed or parsed[2] is None:
        return None
    make, model, year = parsed
    db = Path(db_path)
    if not db.exists():
        return None
    # parse_vehicle keeps up to two model words ('A4 2' from 'A4 2.0T'); the badge alone is what the DB holds.
    return donor_pool(make, model.split()[0] if model else model, year, db)


def scoped_donors(pool: dict[str, Any], scope: str) -> list[dict[str, Any]]:
    if scope == "generic":
        return []
    own = list(pool["matched"])
    if scope == "engine":
        return own + list(pool["engine_family"])
    if scope == "chassis":
        return own + list(pool["structural"])
    # chassis_engine: your own car's bodies, plus body siblings that also share your engine family.
    engine_models = {(r["make"].casefold(), r["model"].casefold()) for r in pool["engine_family"]}
    both = [r for r in pool["structural"] if (r["make"].casefold(), r["model"].casefold()) in engine_models]
    return own + both


def _car(row: dict[str, Any]) -> str:
    years = f"{row['year_start']}–{row['year_end']}"
    styles = f" ({row['styles']})" if row.get("styles") else ""
    return f"{row['make']} {row['model']}{styles}, {years}"


def donor_markdown(donors: list[dict[str, str]], pool: dict[str, Any] | None) -> list[str]:
    """The **Donor Cars:** block for one fix: one entry per tagged part."""
    if not donors:
        return []
    out = ["**Donor Cars:**", ""]
    yours = "/".join(pool["your_codes"]) if pool else ""
    for d in donors:
        part, scope = d["part"], d["scope"]
        if scope == "generic":
            out.append(f"- {part}: not car-specific. Buy new.")
            continue
        if pool is None:
            out.append(f"- {part} ({SCOPE_LABEL[scope]}): add a vehicle with year, make and model to list donors.")
            continue
        rows = scoped_donors(pool, scope)
        if not rows:
            out.append(f"- {part} ({SCOPE_LABEL[scope]}): no donors in the data for this car yet.")
            continue
        out.append(f"- {part} ({SCOPE_LABEL[scope]}):")
        for r in rows:
            note = f" — {r['note']}" if r.get("note") else ""
            flag = ""
            if r.get("code_match") is False:
                flag = f" Different engine code ({'/'.join(r['engine_codes'])} vs your {yours}): match the part number first."
            out.append(f"  - {_car(r)}{note} [{r['confidence']}]{flag}")
    out.append("")
    out.append("Donors come from shared body and engine-family data, not a parts catalog. "
               "Check the part number on the donor part against yours before you buy or pull it.")
    return out + [""]
