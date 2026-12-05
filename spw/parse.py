from __future__ import annotations

import csv
import sqlite3
from pathlib import Path
from typing import Any

from spw import CURATED_SQL_PATH, DEFAULT_DB_PATH, REPO_ROOT
from spw.data import PARSE_STATS, iter_edc_rows

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS vehicles(
    id INTEGER PRIMARY KEY,
    make TEXT,
    model TEXT,
    styles TEXT,
    wheelbase TEXT,
    construction TEXT,
    drive TEXT,
    year_start INT,
    year_end INT,
    alt_models TEXT,
    remarks TEXT,
    source TEXT DEFAULT 'EDC-1057'
);
CREATE TABLE IF NOT EXISTS clusters(
    cluster_id TEXT PRIMARY KEY,
    type TEXT,
    label TEXT,
    source TEXT
);
CREATE TABLE IF NOT EXISTS membership(
    vehicle_id INT,
    cluster_id TEXT,
    scope TEXT,
    confidence TEXT,
    note TEXT
);
CREATE TABLE IF NOT EXISTS verdicts(
    id INTEGER PRIMARY KEY,
    date TEXT,
    part TEXT,
    method TEXT,
    cluster_id TEXT,
    result TEXT,
    notes TEXT
);
CREATE INDEX IF NOT EXISTS idx_vehicles_make_model_year ON vehicles(make, model, year_start, year_end);
CREATE INDEX IF NOT EXISTS idx_membership_cluster ON membership(cluster_id);
CREATE INDEX IF NOT EXISTS idx_membership_vehicle ON membership(vehicle_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_membership_unique ON membership(vehicle_id, cluster_id, scope);
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA_SQL)


def _remove_edc_rows(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        DELETE FROM membership
        WHERE vehicle_id IN (SELECT id FROM vehicles WHERE source = 'EDC-1057')
           OR cluster_id IN (SELECT cluster_id FROM clusters WHERE source = 'EDC-1057')
        """
    )
    conn.execute("DELETE FROM verdicts WHERE method = 'consistency-check'")
    conn.execute("DELETE FROM vehicles WHERE source = 'EDC-1057'")
    conn.execute("DELETE FROM clusters WHERE source = 'EDC-1057'")


def _remove_flat_rows(conn: sqlite3.Connection) -> None:
    conn.execute(
        "DELETE FROM membership WHERE vehicle_id IN (SELECT id FROM vehicles WHERE source = 'flat') "
        "OR cluster_id IN (SELECT cluster_id FROM clusters WHERE source = 'flat')"
    )
    conn.execute("DELETE FROM vehicles WHERE source = 'flat'")
    conn.execute("DELETE FROM clusters WHERE source = 'flat'")


def parse_pdf(source_path: str | Path, db_path: str | Path = DEFAULT_DB_PATH) -> dict[str, Any]:
    source = Path(source_path)
    db_file = Path(db_path)
    db_file.parent.mkdir(parents=True, exist_ok=True)
    rows = iter_edc_rows()
    inserted_vehicle_count = 0
    with sqlite3.connect(db_file) as conn:
        ensure_schema(conn)
        _remove_edc_rows(conn)
        _remove_flat_rows(conn)
        inserted_clusters: set[str] = set()
        for row in rows:
            if row.cluster_id not in inserted_clusters:
                conn.execute(
                    "INSERT INTO clusters(cluster_id, type, label, source) VALUES (?, 'structural', ?, 'EDC-1057')",
                    (row.cluster_id, row.cluster_label or row.cluster_id),
                )
                inserted_clusters.add(row.cluster_id)
            cursor = conn.execute(
                """
                INSERT INTO vehicles(make, model, styles, wheelbase, construction, drive, year_start, year_end, alt_models, remarks, source)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'EDC-1057')
                """,
                (
                    row.make,
                    row.model,
                    row.styles,
                    row.wheelbase,
                    row.construction,
                    row.drive,
                    row.year_start,
                    row.year_end,
                    row.alt_models,
                    row.remarks,
                ),
            )
            vehicle_id = int(cursor.lastrowid)
            inserted_vehicle_count += 1
            conn.execute(
                "INSERT INTO membership(vehicle_id, cluster_id, scope, confidence, note) VALUES (?, ?, 'structural', 'edc', '')",
                (vehicle_id, row.cluster_id),
            )
        conn.commit()
    raw_rows = PARSE_STATS["raw_rows"]
    skipped_rows = PARSE_STATS["skipped_rows"]
    return {
        "source_path": str(source),
        "source_available": source.exists(),
        "raw_rows": raw_rows,
        "skipped_rows": skipped_rows,
        "skipped_ratio": skipped_rows / raw_rows if raw_rows else 0.0,
        "unique_vehicles": inserted_vehicle_count,
        "structural_clusters": len(inserted_clusters),
    }


FLAT_CSV_PATH = REPO_ROOT / "vehicles_flat.csv"
FLAT_SOURCE = "flat"
VEHICLE_COLUMNS = ("make", "model", "styles", "wheelbase", "construction", "drive", "year_start", "year_end", "alt_models", "remarks")
REQUIRED_CSV_COLUMNS = VEHICLE_COLUMNS + ("cluster_id", "scope", "confidence", "note")
CLUSTER_TYPES = {"structural": "structural", "engine-loop": "engine_family", "engine-loop-partial": "engine_family", "platform": "platform"}


def _year(value: str) -> int | None:
    value = (value or "").strip()
    return int(value) if value.isdigit() else None


def load_flat_csv(csv_path: str | Path = FLAT_CSV_PATH, db_path: str | Path = DEFAULT_DB_PATH) -> dict[str, Any]:
    """Load the built vehicles_flat.csv export into the lookup DB.

    Replaces the seed EDC rows and any earlier flat load. Rows marked
    confidence=curated are left to curated.sql so they are not doubled.
    """
    csv_file = Path(csv_path)
    db_file = Path(db_path)
    db_file.parent.mkdir(parents=True, exist_ok=True)
    with csv_file.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        missing = [col for col in REQUIRED_CSV_COLUMNS if col not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{csv_file} is missing required columns: {', '.join(missing)}")
        rows = list(reader)
    skipped = 0
    vehicle_ids: dict[tuple, int] = {}
    clusters: set[str] = set()
    memberships = 0
    with sqlite3.connect(db_file) as conn:
        ensure_schema(conn)
        _remove_edc_rows(conn)
        _remove_flat_rows(conn)
        for row in rows:
            scope = (row.get("scope") or "").strip()
            cluster_id = (row.get("cluster_id") or "").strip()
            if row.get("confidence") == "curated" or not scope or not cluster_id or scope not in CLUSTER_TYPES:
                skipped += 1
                continue
            values = tuple(
                _year(row.get(col, "")) if col in ("year_start", "year_end") else (row.get(col) or "").strip()
                for col in VEHICLE_COLUMNS
            )
            # Same identity key spw validate uses; first row's other fields win.
            key = (values[0].casefold(), values[1].casefold(), values[2].casefold(), values[6], values[7])
            vehicle_id = vehicle_ids.get(key)
            if vehicle_id is None:
                cursor = conn.execute(
                    f"INSERT INTO vehicles({', '.join(VEHICLE_COLUMNS)}, source) VALUES ({', '.join('?' for _ in VEHICLE_COLUMNS)}, ?)",
                    values + (FLAT_SOURCE,),
                )
                vehicle_id = int(cursor.lastrowid)
                vehicle_ids[key] = vehicle_id
            if cluster_id not in clusters:
                conn.execute(
                    "INSERT OR IGNORE INTO clusters(cluster_id, type, label, source) VALUES (?, ?, ?, ?)",
                    (cluster_id, CLUSTER_TYPES[scope], (row.get("note") or cluster_id).strip(), FLAT_SOURCE),
                )
                clusters.add(cluster_id)
            cursor = conn.execute(
                "INSERT OR IGNORE INTO membership(vehicle_id, cluster_id, scope, confidence, note) VALUES (?, ?, ?, ?, ?)",
                (vehicle_id, cluster_id, scope, (row.get("confidence") or "").strip(), (row.get("note") or "").strip()),
            )
            memberships += cursor.rowcount
        conn.commit()
    return {
        "source_path": str(csv_file),
        "csv_rows": len(rows),
        "skipped_rows": skipped,
        "unique_vehicles": len(vehicle_ids),
        "clusters": len(clusters),
        "memberships": memberships,
    }


def apply_curated_sql(db_path: str | Path = DEFAULT_DB_PATH, sql_path: str | Path = CURATED_SQL_PATH) -> None:
    db_file = Path(db_path)
    db_file.parent.mkdir(parents=True, exist_ok=True)
    sql_text = Path(sql_path).read_text(encoding="utf-8")
    with sqlite3.connect(db_file) as conn:
        ensure_schema(conn)
        conn.executescript(sql_text)
        conn.commit()
