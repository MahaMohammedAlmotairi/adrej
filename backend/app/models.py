"""SQLAlchemy ORM models for Adrej."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator

from app.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class UTCDateTime(TypeDecorator):
    """Timezone-aware UTC datetime column.

    SQLite has no timezone support, so values are stored as naive UTC and the
    UTC timezone is attached again when they are read back.
    """

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("UTCDateTime requires a timezone-aware datetime.")
        return value.astimezone(timezone.utc).replace(tzinfo=None)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return value.replace(tzinfo=timezone.utc)


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    legal_form: Mapped[str] = mapped_column(String(50), default="LLC")
    market: Mapped[str] = mapped_column(String(50), default="Main")

    # Planned offering values typed by the company (used by CODE rules).
    expected_market_value: Mapped[float | None] = mapped_column(Float)
    public_ownership_percentage: Mapped[float | None] = mapped_column(Float)

    # Yes/no answers that decide whether conditional requirements apply (applies_if).
    has_employee_share_plan: Mapped[bool] = mapped_column(Boolean, default=False)
    has_material_restructuring: Mapped[bool] = mapped_column(Boolean, default=False)

    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)

    documents: Mapped[list["Document"]] = relationship(back_populates="company")
    assessments: Mapped[list["Assessment"]] = relationship(back_populates="company")


class Requirement(Base):
    """One atomic item from the CMA readiness checklist (v6)."""

    __tablename__ = "requirements"

    checklist_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    source_article: Mapped[str | None] = mapped_column(Text)
    source_article_2026: Mapped[str | None] = mapped_column(Text)
    paragraph: Mapped[str | None] = mapped_column(String(50))
    chapter: Mapped[str | None] = mapped_column(Text)
    condition_text: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str | None] = mapped_column(String(255))
    special_handling: Mapped[str | None] = mapped_column(Text)
    evidence_document: Mapped[str | None] = mapped_column(String(255), index=True)
    evidence_note: Mapped[str | None] = mapped_column(Text)

    # Who evaluates the item: MODEL, DOC, CODE, or INFO (not scored).
    evaluated_by: Mapped[str] = mapped_column(String(10), index=True)
    score_group: Mapped[str | None] = mapped_column(String(30))
    is_critical: Mapped[bool] = mapped_column(Boolean, default=False)
    required_at: Mapped[str | None] = mapped_column(String(30))
    applies_if: Mapped[str | None] = mapped_column(String(50))
    parent_check: Mapped[str | None] = mapped_column(String(20))

    # CODE items only: compare a company profile field with a threshold.
    profile_field: Mapped[str | None] = mapped_column(String(50))
    operator: Mapped[str | None] = mapped_column(String(30))
    expected_value: Mapped[float | None] = mapped_column(Float)
    default_gap: Mapped[str | None] = mapped_column(Text)
    default_recommendation: Mapped[str | None] = mapped_column(Text)

    # MODEL items only: checking steps passed to the AI evaluator.
    guidance: Mapped[str | None] = mapped_column(Text)
    review_status: Mapped[str | None] = mapped_column(String(20))


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    document_type: Mapped[str] = mapped_column(String(255))
    original_name: Mapped[str] = mapped_column(String(255))
    file_path: Mapped[str] = mapped_column(String(500))
    extracted_text: Mapped[str | None] = mapped_column(Text)
    uploaded_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)

    company: Mapped[Company] = relationship(back_populates="documents")
    pages: Mapped[list["DocumentPage"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="DocumentPage.page_number",
    )


class DocumentPage(Base):
    """Text of one page of an uploaded document, kept with its real page number."""

    __tablename__ = "document_pages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"), index=True)
    page_number: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)

    document: Mapped[Document] = relationship(back_populates="pages")


class Assessment(Base):
    __tablename__ = "assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
    overall_score: Mapped[float | None] = mapped_column(Float)
    readiness_level: Mapped[str | None] = mapped_column(String(20))

    company: Mapped[Company] = relationship(back_populates="assessments")
    results: Mapped[list["AssessmentResult"]] = relationship(back_populates="assessment")


class AssessmentResult(Base):
    """Evaluation outcome for one checklist item within one assessment."""

    __tablename__ = "assessment_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    assessment_id: Mapped[int] = mapped_column(ForeignKey("assessments.id"), index=True)
    checklist_id: Mapped[str] = mapped_column(ForeignKey("requirements.checklist_id"))
    status: Mapped[str | None] = mapped_column(String(50))
    evidence: Mapped[str | None] = mapped_column(Text)
    gap: Mapped[str | None] = mapped_column(Text)
    recommendation: Mapped[str | None] = mapped_column(Text)

    assessment: Mapped[Assessment] = relationship(back_populates="results")
    requirement: Mapped[Requirement] = relationship()
