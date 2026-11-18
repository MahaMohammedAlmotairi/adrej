"""Small, idempotent schema upgrades for existing adrej.db files.

The project has no migration tool: init_db() calls create_all(), which creates
missing tables but never changes existing ones. Each function here brings an
older table up to date and does nothing when it already is.
"""

import logging

from sqlalchemy import Engine, MetaData, inspect, text

from app.models import Company, LegalForm, Market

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
]


def add_missing_columns(engine: Engine) -> None:
    """Add the ADDED_COLUMNS that an older adrej.db does not have yet."""
    inspector = inspect(engine)
    with engine.begin() as conn:
        for table, column, sql_type in ADDED_COLUMNS:
            if not inspector.has_table(table):
                continue
            if column in {c["name"] for c in inspector.get_columns(table)}:
                continue
            conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {sql_type}"))
            logger.warning("Added the %s.%s column.", table, column)
