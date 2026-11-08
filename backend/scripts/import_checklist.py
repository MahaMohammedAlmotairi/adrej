"""Load the CMA readiness checklist (v8) into the requirements table.

Run from the backend/ folder:
    python -m scripts.import_checklist

The import is an upsert keyed on checklist_id, so running it again updates
existing rows instead of creating duplicates.
"""

import sys

import pandas as pd

from app.database import BACKEND_DIR, SessionLocal, init_db
from app.models import Requirement

CHECKLIST_PATH = BACKEND_DIR / "data" / "Adrej_CMA_Readiness_Checklist_v8.xlsx"
SHEET_NAME = "Readiness Checklist"
EXPECTED_COUNT = 282

EVALUATED_BY_VALUES = {"MODEL", "DOC", "CODE", "INFO"}

# Excel header -> Requirement column. Team-only columns (decision_note,
# condition_text_2024, change_2026, reference_change_2026, external_party,
# changed_in_v8) are not imported.
COLUMN_MAP = {
    "Checklist ID": "checklist_id",
    "Source Article": "source_article",
    "source_article_2026": "source_article_2026",
    "paragraph": "paragraph",
    "Chapter": "chapter",
    "Condition Text": "condition_text",
    "Category": "category",
    "Special Handling": "special_handling",
    "evidence_document": "evidence_document",
    "evidence_note": "evidence_note",
    "evaluated_by": "evaluated_by",
    "score_group": "score_group",
    "is_critical": "is_critical",
    "required_at": "required_at",
    "applies_if": "applies_if",
    "parent_check": "parent_check",
    "field": "profile_field",
    "operator": "operator",
    "expected_value": "expected_value",
    "default_gap": "default_gap",
    "default_recommendation": "default_recommendation",
    "regulation_text": "regulation_text",
    "guidance": "guidance",
    "review_status": "review_status",
}


def clean(value):
    """Convert NaN/blank cells to None and strip whitespace from strings."""
    if pd.isna(value):
        return None
    value = str(value).strip()
    return value or None


def convert_types(row: dict) -> dict:
    """Turn the text read from Excel into the right types and check the values."""
    item = row["checklist_id"]

    if row["evaluated_by"] not in EVALUATED_BY_VALUES:
        sys.exit(f"{item}: evaluated_by must be one of {sorted(EVALUATED_BY_VALUES)}, got {row['evaluated_by']!r}")

    row["is_critical"] = row["is_critical"] in ("1", "1.0")

    if row["expected_value"] is not None:
        row["expected_value"] = float(row["expected_value"])

    if row["evaluated_by"] == "CODE":
        missing = [k for k in ("profile_field", "operator", "expected_value") if row[k] is None]
        if missing:
            sys.exit(f"{item}: CODE items need {missing}")
    return row


def load_rows() -> list[dict]:
    df = pd.read_excel(CHECKLIST_PATH, sheet_name=SHEET_NAME, dtype=str)

    missing = [col for col in COLUMN_MAP if col not in df.columns]
    if missing:
        sys.exit(f"Missing columns in '{SHEET_NAME}': {missing}")

    df = df[list(COLUMN_MAP)].rename(columns=COLUMN_MAP)
    rows = [{key: clean(val) for key, val in record.items()} for record in df.to_dict("records")]
    rows = [row for row in rows if row["checklist_id"]]

    ids = [row["checklist_id"] for row in rows]
    duplicates = sorted({i for i in ids if ids.count(i) > 1})
    if duplicates:
        sys.exit(f"Duplicate checklist IDs in the sheet: {duplicates}")
    return [convert_types(row) for row in rows]


def main() -> None:
    init_db()
    rows = load_rows()

    inserted = updated = 0
    with SessionLocal() as db:
        existing = {r.checklist_id: r for r in db.query(Requirement).all()}
        for row in rows:
            requirement = existing.get(row["checklist_id"])
            if requirement is None:
                db.add(Requirement(**row))
                inserted += 1
            else:
                for field, value in row.items():
                    setattr(requirement, field, value)
                updated += 1
        db.commit()
        total = db.query(Requirement).count()

    print(f"Read {len(rows)} items from '{SHEET_NAME}'.")
    print(f"Inserted: {inserted}, updated: {updated}, total in database: {total}.")
    if total != EXPECTED_COUNT:
        print(f"WARNING: expected {EXPECTED_COUNT} requirements, found {total}.")


if __name__ == "__main__":
    main()
