"""Pydantic models that define the API response shapes."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, ValidationInfo, field_validator
from pydantic_core import PydanticCustomError

from app.models import LegalForm, Market

# Saudi Arabia is UTC+3 all year (no daylight saving), so a fixed offset is exact
# and avoids needing the tzdata package on Windows.
RIYADH_TZ = timezone(timedelta(hours=3))

# Largest value a SQLite INTEGER / BigInteger column can hold.
BIGINT_MAX = 2**63 - 1

# Percentages are sent to the frontend as JSON numbers, not Pydantic's default decimal strings.
Percent = Annotated[
    Decimal,
    Field(ge=0, le=100, max_digits=5, decimal_places=2),
    PlainSerializer(float, return_type=float, when_used="json"),
]


def today_in_riyadh() -> date:
    return datetime.now(RIYADH_TZ).date()


class HealthOut(BaseModel):
    status: str
    database: str


class CompanyProfileUpdate(BaseModel):
    """The IPO readiness questions on the profile page (PUT /profile replaces all of them).

    Every field may be null so a partly answered profile can be saved; whether the
    profile is complete is reported separately by CompanyOut.profile_complete.
    """

    legal_form: LegalForm | None = None
    market: Market | None = None
    expected_market_value: int | None = Field(default=None, ge=0, le=BIGINT_MAX)
    public_ownership_percentage: Percent | None = None
    has_employee_share_plan: bool | None = None
    has_material_restructuring: bool | None = None
    # Declared after has_material_restructuring so its validator can read that answer;
    # validate_default makes the "required when true" check run when it is omitted.
    material_restructuring_completed_on: date | None = Field(default=None, validate_default=True)
    has_government_approvals: bool | None = None

    @field_validator("material_restructuring_completed_on")
    @classmethod
    def check_restructuring_date(cls, value: date | None, info: ValidationInfo) -> date | None:
        if info.data.get("has_material_restructuring") is not True:
            # No restructuring (or not answered yet): a completion date makes no sense, so drop it.
            return None
        if value is None:
            raise PydanticCustomError(
                "restructuring_date_required", "Required when has_material_restructuring is true."
            )
        if value > today_in_riyadh():
            raise PydanticCustomError("date_in_future", "The date must not be in the future.")
        return value


class CompanyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    legal_form: LegalForm | None
    market: Market | None
    expected_market_value: int | None
    public_ownership_percentage: Percent | None
    has_employee_share_plan: bool | None
    has_material_restructuring: bool | None
    material_restructuring_completed_on: date | None
    has_government_approvals: bool | None
    created_at: datetime
    # Computed by Company.missing_profile_fields; analyses may only start when complete.
    profile_complete: bool
    missing_fields: list[str] = Field(validation_alias="missing_profile_fields")


class DocumentOut(BaseModel):
    """Document metadata; the full extracted text is deliberately left out."""

    id: int
    document_type: str
    original_name: str
    uploaded_at: datetime
    text_length: int


class DocumentUploadOut(DocumentOut):
    warning: str | None = None


class DocumentTypeOut(BaseModel):
    """One uploadable document type (GET /document-types)."""

    model_config = ConfigDict(from_attributes=True)

    code: str
    name_ar: str
    description_ar: str
    icon: str
    display_order: int
    condition_count: int
    critical_count: int
    required: bool
    allow_multiple: bool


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
    regulation_text: str | None
    guidance: str | None
    review_status: str | None


class AssessmentElementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    element_id: str
    text: str
    # The official Arabic text of the paragraph, or null (then `text`, the English, is shown).
    text_ar: str | None
    verdict: str
    document: str | None
    page: int | None
    quote: str | None
    quote_verified: bool
    note: str | None
    note_ar: str | None


class AssessmentResultOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    checklist_id: str
    # The requirement, for the report: its text, where it comes from, its group and whether it is critical.
    title: str | None
    reference: str | None
    score_group: str | None
    is_critical: bool
    status: str | None
    # high or medium for a gap; null for Met, Not Applicable and Pending AI Review.
    severity: str | None
    evidence: str | None
    gap: str | None
    recommendation: str | None
    # The same in Arabic, next to the English. gap_ar and recommendation_ar are null on assessments saved
    # before the Arabic output; a text whose translation failed its checks is kept in English inside them.
    title_ar: str | None
    status_ar: str | None
    gap_ar: str | None
    recommendation_ar: str | None
    arabic_version: str | None
    # Short Arabic title (at most 8 words): stored on the result, else from data/short_titles.json, else the beginning
    # of the regulation text and "…" (app/services/short_titles.py).
    short_title: str
    prompt_version: str | None
    elements: list[AssessmentElementOut]


class GroupScoreOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    group: str
    weight: int
    earned: float
    scoreable: int
    # A whole number, rounded half up in app/services/scoring.py.
    score: int | None


class CriticalItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    checklist_id: str
    # "Not Met", or "Insufficient Evidence" (no proof found: check the right document was uploaded)
    status: str


class AssessmentSummaryOut(BaseModel):
    """One line of the company's assessment history (GET /assessments), without the results."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    status: str
    # A whole number: Assessment.display_score (older one-decimal scores rounded half up on read).
    overall_score: int | None = Field(validation_alias="display_score")
    readiness_level: str | None


class AssessmentDocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    document_type: str
    original_name: str
    page_count: int


class NextStepOut(BaseModel):
    """A requirement for the stage after the company hires its advisors (not scored)."""

    model_config = ConfigDict(from_attributes=True)

    checklist_id: str
    title: str | None = Field(validation_alias="condition_text")
    title_ar: str | None = None
    reference: str | None
    evidence_document: str | None


class AssessmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company_id: int
    created_at: datetime
    # in_progress, completed or failed. Poll GET /assessments/{id} until it is not in_progress.
    status: str
    # A whole number: Assessment.display_score (rounded half up in app/services/scoring.py; an assessment saved
    # before 2026-12-01 keeps its one-decimal score in the database and is rounded the same way on read).
    overall_score: int | None = Field(validation_alias="display_score")
    readiness_level: str | None
    capped_by_critical_item: bool
    critical_items: list[CriticalItemOut]
    groups: list[GroupScoreOut] = Field(validation_alias="group_scores")
    # For the report: a summary written by code (null until completed), the documents the assessment
    # was run on, and the requirements that come after hiring advisors (not scored).
    summary: str | None
    summary_en: str | None
    documents: list[AssessmentDocumentOut]
    next_steps: list[NextStepOut]
    results: list[AssessmentResultOut]
