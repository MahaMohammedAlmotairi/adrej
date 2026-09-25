"""Pydantic models that define the API response shapes."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class HealthOut(BaseModel):
    status: str
    database: str


class CompanyCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=255)
    legal_form: str = Field(default="LLC", min_length=1, max_length=50)
    market: str = Field(default="Main", min_length=1, max_length=50)


class CompanyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    legal_form: str
    market: str
    created_at: datetime


class DocumentOut(BaseModel):
    """Document metadata; the full extracted text is deliberately left out."""

    id: int
    document_type: str
    original_name: str
    uploaded_at: datetime
    text_length: int


class DocumentUploadOut(DocumentOut):
    warning: str | None = None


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
