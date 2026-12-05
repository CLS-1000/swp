from pathlib import Path

from spw.lookup import donor_pool
from spw.parse import apply_curated_sql, load_flat_csv


def build_db(tmp_path: Path) -> Path:
    db_path = tmp_path / "clone_clusters.db"
    load_flat_csv(db_path=db_path)
    apply_curated_sql(db_path)
    return db_path


def test_b7_a4_finds_ea113_engine_family(tmp_path: Path) -> None:
    db_path = build_db(tmp_path)
    result = donor_pool("Audi", "A4", 2007, db_path)
    engine = {(row["make"], row["model"]) for row in result["engine_family"]}
    assert ("Volkswagen", "Jetta") in engine
    assert ("Audi", "A3") in engine
    assert any(row["cluster_id"] == "EA113-20T" for row in result["engine_family"])


def test_reload_does_not_duplicate(tmp_path: Path) -> None:
    db_path = build_db(tmp_path)
    first = load_flat_csv(db_path=db_path)
    second = load_flat_csv(db_path=db_path)
    assert first["unique_vehicles"] == second["unique_vehicles"]
    assert first["memberships"] == second["memberships"]


def test_flat_load_passes_validate(tmp_path: Path) -> None:
    from spw.validate import validate_database

    db_path = build_db(tmp_path)
    assert validate_database(db_path)["duplicate_tuples"] == 0


def test_parse_after_load_replaces_flat_rows(tmp_path: Path) -> None:
    import sqlite3

    from spw.parse import parse_pdf

    db_path = build_db(tmp_path)
    parse_pdf(tmp_path / "missing.pdf", db_path)
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM vehicles WHERE source = 'flat'").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM vehicles WHERE source = 'curated'").fetchone()[0] > 0
    load_flat_csv(db_path=db_path)
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM vehicles WHERE source = 'EDC-1057'").fetchone()[0] == 0


def test_bad_csv_headers_leave_db_untouched(tmp_path: Path) -> None:
    import sqlite3

    import pytest

    db_path = build_db(tmp_path)
    with sqlite3.connect(db_path) as conn:
        before = conn.execute("SELECT COUNT(*) FROM vehicles").fetchone()[0]
    bad = tmp_path / "bad.csv"
    bad.write_text("make,model\nAudi,A4\n", encoding="utf-8")
    with pytest.raises(ValueError, match="missing required columns"):
        load_flat_csv(bad, db_path)
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM vehicles").fetchone()[0] == before
