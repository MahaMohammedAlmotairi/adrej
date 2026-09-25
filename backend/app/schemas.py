"""Pydantic models that define the API response shapes."""

from pydantic import BaseModel, ConfigDict


class HealthOut(BaseModel):
    status: str
    database: str


class RequirementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    checklist_id: str
    source_article: str | None
    chapter: str | None
    condition_text: str | None
    category: str | None
    special_handling: str | None
    evidence_document: str | None
    evidence_note: str | None
