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
