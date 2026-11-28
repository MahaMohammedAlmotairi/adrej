"""Small, idempotent schema upgrades for existing adrej.db files.

The project has no migration tool: init_db() calls create_all(), which creates
missing tables but never changes existing ones. Each function here brings an
older table up to date and does nothing when it already is.
"""

import logging
import os
from pathlib import Path

from sqlalchemy import Engine, MetaData, inspect, text

from app.models import Company, LegalForm, Market
from app.services import crypto

logger = logging.getLogger(__name__)

# Old free-text values that clearly mean one enum value (compared trimmed and lowercased).
# Anything else becomes NULL and the user answers the question again on the profile page.
LEGAL_FORM_ALIASES = {
    "llc": LegalForm.LLC,
    "limited liability company": LegalForm.LLC,
    "ذات مسؤولية محدودة": LegalForm.LLC,
    "شركة ذات مسؤولية محدودة": LegalForm.LLC,
    "jsc": LegalForm.JSC,
    "joint stock company": LegalForm.JSC,
    "مساهمة": LegalForm.JSC,
    "شركة مساهمة": LegalForm.JSC,
}
MARKET_ALIASES = {
    "main": Market.MAIN,
    "main market": Market.MAIN,
    "السوق الرئيسية": Market.MAIN,
}


def map_legacy_value(value: str | None, aliases: dict) -> str | None:
    if value is None:
        return None
    match = aliases.get(value.strip().lower())
    return match.value if match else None


def upgrade_companies_table(engine: Engine) -> None:
    """Rebuild a pre-profile-questions companies table with the current schema.

    The old table had legal_form and market as free text NOT NULL. SQLite cannot drop
    NOT NULL in place, so the table is rebuilt (SQLite's documented procedure: create
    the new table, copy, drop the old one, rename) and old values are mapped to the enums.
    """
    inspector = inspect(engine)
    if not inspector.has_table("companies"):
        return
    if "expected_market_value" in {column["name"] for column in inspector.get_columns("companies")}:
        return

    new_table = Company.__table__.to_metadata(MetaData(), name="companies_new")
    with engine.begin() as conn:
        rows = conn.execute(text("SELECT id, name, legal_form, market, created_at FROM companies")).mappings().all()
        new_table.create(conn)
        for row in rows:
            legal_form = map_legacy_value(row["legal_form"], LEGAL_FORM_ALIASES)
            market = map_legacy_value(row["market"], MARKET_ALIASES)
            conn.execute(
                text(
                    "INSERT INTO companies_new (id, name, legal_form, market, created_at) "
                    "VALUES (:id, :name, :legal_form, :market, :created_at)"
                ),
                {**row, "legal_form": legal_form, "market": market},
            )
            logger.warning(
                "companies.id=%s: legal_form %r -> %r, market %r -> %r",
                row["id"], row["legal_form"], legal_form, row["market"], market,
            )
        conn.execute(text("DROP TABLE companies"))
        conn.execute(text("ALTER TABLE companies_new RENAME TO companies"))
    logger.warning("Upgraded the companies table (%d rows) with the profile question columns.", len(rows))


# Columns added to existing tables after they were first created: (table, column, SQL type).
# SQLite can add a nullable column in place, so these need no table rebuild.
ADDED_COLUMNS = [
    ("companies", "has_government_approvals", "BOOLEAN"),
    ("requirements", "regulation_text", "TEXT"),
    ("assessment_results", "prompt_version", "VARCHAR(10)"),
    ("assessment_results", "gap_ar", "TEXT"),
    ("assessment_results", "recommendation_ar", "TEXT"),
    ("assessment_results", "arabic_version", "VARCHAR(10)"),
    ("assessment_elements", "note_ar", "TEXT"),
    # Assessments saved before this column were evaluated in the request, so they are complete.
    ("assessments", "status", "VARCHAR(20) NOT NULL DEFAULT 'completed'"),
    # Acceptances saved before 2026-11-28 did not record the language: NULL.
    ("policy_acceptances", "language", "VARCHAR(2)"),
]


def add_missing_columns(engine: Engine) -> None:
    """Add the columns an older adrej.db does not have yet.

    First the ADDED_COLUMNS, which need a specific type or default. Then every other column of the current models
    that an existing table lacks (found 2026-11-26: a requirements table made before checklist v6 had no
    source_article_2026, score_group, evaluated_by and 12 more, so GET /document-types and the checklist import
    failed). These are added as nullable columns: SQLite cannot add a NOT NULL column without a default, and
    `python -m scripts.import_checklist` fills the requirements columns.
    """
    from app.database import Base  # imported here: app.database imports this module in init_db()

    inspector = inspect(engine)
    existing = {
        table: {c["name"] for c in inspector.get_columns(table)}
        for table in inspector.get_table_names()
    }
    with engine.begin() as conn:
        for table, column, sql_type in ADDED_COLUMNS:
            if table not in existing or column in existing[table]:
                continue
            conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {sql_type}"))
            existing[table].add(column)
            logger.warning("Added the %s.%s column.", table, column)
        for model_table in Base.metadata.sorted_tables:
            if model_table.name not in existing:
                continue  # create_all() creates it with every column
            for column in model_table.columns:
                if column.name in existing[model_table.name]:
                    continue
                sql_type = column.type.compile(dialect=engine.dialect)
                conn.execute(text(f"ALTER TABLE {model_table.name} ADD COLUMN {column.name} {sql_type}"))
                logger.warning("Added the %s.%s column.", model_table.name, column.name)


# Columns that hold company document content and are stored encrypted (app.models, EncryptedText).
ENCRYPTED_COLUMNS = [
    ("documents", "extracted_text"),
    ("document_pages", "text"),
    ("assessment_results", "evidence"),
    ("assessment_results", "gap"),
    ("assessment_results", "recommendation"),
    ("assessment_results", "gap_ar"),
    ("assessment_results", "recommendation_ar"),
    ("assessment_elements", "quote"),
    ("assessment_elements", "note"),
    ("assessment_elements", "note_ar"),
]


def encrypt_existing_rows(engine: Engine) -> None:
    """Encrypt the ENCRYPTED_COLUMNS values saved before encryption at rest. Running it again changes nothing.

    Works on the raw stored text (not through the ORM). A value that decrypts with the current key is left as it
    is. A value that has the form of a Fernet token but does not decrypt (another key, or modified) is also left
    as it is and only counted, so it is never encrypted twice; reading it later gives the decryption error.
    Anything else is plaintext and is encrypted. Only counts are logged, never values.
    """
    # The schema is read before the transaction: an inspector used inside it can roll it back on a shared connection.
    inspector = inspect(engine)
    present = [
        (table, column) for table, column in ENCRYPTED_COLUMNS
        if inspector.has_table(table) and column in {c["name"] for c in inspector.get_columns(table)}
    ]
    encrypted = unreadable = 0
    with engine.begin() as conn:
        for table, column in present:
            rows = conn.execute(text(f"SELECT id, {column} FROM {table} WHERE {column} IS NOT NULL")).all()
            for row_id, value in rows:
                if crypto.looks_encrypted(value):
                    try:
                        crypto.decrypt_text(value)
                    except crypto.DecryptionError:
                        unreadable += 1
                    continue
                conn.execute(
                    text(f"UPDATE {table} SET {column} = :value WHERE id = :id"),
                    {"value": crypto.encrypt_text(value), "id": row_id},
                )
                encrypted += 1
    if encrypted:
        logger.warning("Encrypted %d stored value(s) saved before encryption at rest.", encrypted)
    if unreadable:
        logger.error("%d stored value(s) cannot be decrypted with the current FILE_ENCRYPTION_KEY.", unreadable)


def encrypt_existing_files(upload_dir: Path) -> None:
    """Encrypt in place the uploaded PDFs written before encryption at rest. Running it again changes nothing.

    A plaintext file is recognised by the PDF magic bytes. The ciphertext is written to a temporary file next to
    it and then swapped in with os.replace, so a crash never leaves a half-written file and no decrypted copy is
    written anywhere. The file keeps its name, so documents.file_path stays valid.
    """
    if not upload_dir.is_dir():
        return
    count = 0
    for path in upload_dir.rglob("*"):
        if not path.is_file():
            continue
        with path.open("rb") as f:
            if f.read(5) != b"%PDF-":
                continue
        temporary = path.with_name(path.name + ".tmp")
        temporary.write_bytes(crypto.encrypt_bytes(path.read_bytes()))
        os.replace(temporary, path)
        count += 1
    if count:
        logger.warning("Encrypted %d uploaded file(s) saved before encryption at rest.", count)
