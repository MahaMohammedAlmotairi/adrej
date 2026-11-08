"""Pydantic models that define the API response shapes."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class HealthOut(BaseModel):
    status: str
    database: str


class CompanyCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=255)
    legal_form: Literal["LLC", "JSC"] = "LLC"
    market: Literal["Main"] = "Main"
    expected_market_value: float | None = Field(default=None, ge=0)
    public_ownership_percentage: float | None = Field(default=None, ge=0, le=100)
    has_employee_share_plan: bool = False
    has_material_restructuring: bool = False


class CompanyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    legal_form: str
    market: str
    expected_market_value: float | None
    public_ownership_percentage: float | None
    has_employee_share_plan: bool
    has_material_restructuring: bool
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



class DocumentPageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    page_number: int
    text: str


class RequirementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    checklist_id: str
    source_article: str | None
    source_article_2026: str | None
    paragraph: str | None
    chapter: str | None
    condition_text: str | None
    category: str | None
    special_handling: str | None
    evidence_document: str | None
    evidence_note: str | None
    evaluated_by: str
    score_group: str | None
    is_critical: bool
    required_at: str | None
    applies_if: str | None
    parent_check: str | None
    profile_field: str | None
    operator: str | None
    expected_value: float | None
    default_gap: str | None
    default_recommendation: str | None
    guidance: str | None
    review_status: str | None
