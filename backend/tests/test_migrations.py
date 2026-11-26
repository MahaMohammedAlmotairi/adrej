"""Tests for upgrading an older adrej.db (run from backend/: python -m pytest)."""

from sqlalchemy import create_engine, inspect, text

from app.migrations import add_missing_columns


def test_missing_columns_are_added_and_rows_kept(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE requirements (checklist_id VARCHAR(20) PRIMARY KEY, evaluated_by VARCHAR(10))"))
        conn.execute(text("INSERT INTO requirements VALUES ('CHK-047', 'MODEL')"))

    add_missing_columns(engine)
    add_missing_columns(engine)  # second run is a no-op

    columns = {c["name"] for c in inspect(engine).get_columns("requirements")}
    assert "regulation_text" in columns
    with engine.connect() as conn:
        assert conn.execute(text("SELECT checklist_id, regulation_text FROM requirements")).all() == [("CHK-047", None)]
    engine.dispose()


def test_an_old_requirements_table_gets_every_model_column(tmp_path):
    """A requirements table made before checklist v6 had 8 columns; the app's start-up must add all the others."""
    from app import auth_models, models  # noqa: F401  (registers every table on Base.metadata)
    from app.database import Base

    engine = create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE requirements (checklist_id VARCHAR(20) PRIMARY KEY, source_article TEXT, "
                          "chapter TEXT, condition_text TEXT)"))
        conn.execute(text("INSERT INTO requirements VALUES ('CHK-047', 'Art. 23', 'Part 4', 'Operating history')"))

    add_missing_columns(engine)
    add_missing_columns(engine)  # second run is a no-op

    columns = {c["name"] for c in inspect(engine).get_columns("requirements")}
    assert {c.name for c in Base.metadata.tables["requirements"].columns} <= columns
    with engine.connect() as conn:
        assert conn.execute(text("SELECT checklist_id, condition_text, score_group FROM requirements")).all() == [
            ("CHK-047", "Operating history", None)]
    engine.dispose()
