"""Allowed upload document types, derived from the checklist."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Requirement

EXCLUDED_TYPE = "none"


def get_allowed_document_types(db: Session) -> list[str]:
    """Distinct evidence_document values from the requirements table, excluding "none"."""
    stmt = (
        select(Requirement.evidence_document)
        .where(Requirement.evidence_document.is_not(None))
        .where(Requirement.evidence_document != EXCLUDED_TYPE)
        .distinct()
        .order_by(Requirement.evidence_document)
    )
    return list(db.scalars(stmt))
