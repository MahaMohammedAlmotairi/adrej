"""Allowed upload document types, derived from the checklist."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Requirement

# "none" = not proven by a document; "company_profile" = values typed in the company form.
EXCLUDED_TYPES = {"none", "company_profile"}


def get_allowed_document_types(db: Session) -> list[str]:
    """Distinct evidence_document values from the requirements table that can be uploaded."""
    stmt = (
        select(Requirement.evidence_document)
        .where(Requirement.evidence_document.is_not(None))
        .where(Requirement.evidence_document.not_in(EXCLUDED_TYPES))
        .distinct()
        .order_by(Requirement.evidence_document)
    )
    return list(db.scalars(stmt))