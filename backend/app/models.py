"""SQLAlchemy ORM models for Adrej."""

import enum
from datetime import date, datetime, timezone
from decimal import Decimal
from fractions import Fraction

from sqlalchemy import BigInteger, Boolean, Date, DateTime, Enum, Float, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, object_session, relationship
from sqlalchemy.types import TypeDecorator

from app.database import Base
from app.services.crypto import EncryptedText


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


class LegalForm(str, enum.Enum):
    LLC = "LLC"
    JSC = "JSC"


class Market(str, enum.Enum):
    # Only the Main Market is in scope for this phase (Nomu is excluded).
    MAIN = "Main"


def _enum_column(enum_class: type[enum.Enum]) -> Enum:
    """Stores the enum's value (e.g. "LLC") as plain text, not a native DB enum."""
    return Enum(
        enum_class,
        native_enum=False,
        length=10,
        values_callable=lambda members: [member.value for member in members],
        validate_strings=True,
    )


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    # The IPO readiness questions. None means "not answered yet".
    legal_form: Mapped[LegalForm | None] = mapped_column(_enum_column(LegalForm))
    market: Mapped[Market | None] = mapped_column(_enum_column(Market))
    expected_market_value: Mapped[int | None] = mapped_column(BigInteger)
    public_ownership_percentage: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    has_employee_share_plan: Mapped[bool | None] = mapped_column(Boolean)
    has_material_restructuring: Mapped[bool | None] = mapped_column(Boolean)
    material_restructuring_completed_on: Mapped[date | None] = mapped_column(Date)
    has_government_approvals: Mapped[bool | None] = mapped_column(Boolean)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)

    documents: Mapped[list["Document"]] = relationship(back_populates="company")
    assessments: Mapped[list["Assessment"]] = relationship(back_populates="company")

    @property
    def missing_profile_fields(self) -> list[str]:
        """Profile fields that must be answered before an analysis can start.

        This is the only place the completeness rule lives; the API exposes it as
        profile_complete / missing_fields so the frontend never re-implements it.
        expected_market_value and public_ownership_percentage are optional.
        """
        missing = [] if (self.name or "").strip() else ["name"]
        missing += [
            field
            for field in (
                "legal_form",
                "market",
                "has_employee_share_plan",
                "has_material_restructuring",
                "has_government_approvals",
            )
            if getattr(self, field) is None
        ]
        if self.has_material_restructuring is True and self.material_restructuring_completed_on is None:
            missing.append("material_restructuring_completed_on")
        return missing

    @property
    def profile_complete(self) -> bool:
        return not self.missing_profile_fields


class Requirement(Base):
    """One atomic item from the CMA readiness checklist (v8)."""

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

    @property
    def title_ar(self) -> str | None:
        """The Arabic title from data/arabic_texts.json, or None (then the English condition_text is shown)."""
        from app.ai.arabic import item_title_ar

        return item_title_ar(self.checklist_id)
    operator: Mapped[str | None] = mapped_column(String(30))
    expected_value: Mapped[float | None] = mapped_column(Float)
    default_gap: Mapped[str | None] = mapped_column(Text)
    default_recommendation: Mapped[str | None] = mapped_column(Text)

    # MODEL items only: the regulation text the AI evaluator splits into elements,
    # and checking steps passed to it.
    regulation_text: Mapped[str | None] = mapped_column(Text)
    guidance: Mapped[str | None] = mapped_column(Text)
    review_status: Mapped[str | None] = mapped_column(String(20))

    @property
    def reference(self) -> str | None:
        """Where the requirement comes from, with the 2026 article numbers the evaluator quotes."""
        regulation = {"LR": "Listing Rules", "CG": "Corporate Governance Regulations"}.get(
            self.checklist_id.split("-")[0], "ROSCO"
        )
        article = self.source_article_2026 or self.source_article
        return f"{regulation} {article}" if article else None


class Document(Base):
    """An uploaded PDF. The file on disk and extracted_text are encrypted (app/services/crypto.py).

    original_name is not encrypted (it is listed and shown in reports): a known limitation.
    """

    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    document_type: Mapped[str] = mapped_column(String(255))
    original_name: Mapped[str] = mapped_column(String(255))
    file_path: Mapped[str] = mapped_column(String(500))
    # Deferred: loaded (and decrypted) only when used, so loading a document to delete it never decrypts it.
    extracted_text: Mapped[str | None] = mapped_column(EncryptedText, deferred=True)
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
    text: Mapped[str] = mapped_column(EncryptedText)

    document: Mapped[Document] = relationship(back_populates="pages")


class Assessment(Base):
    __tablename__ = "assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
    overall_score: Mapped[float | None] = mapped_column(Float)
    readiness_level: Mapped[str | None] = mapped_column(String(20))
    # in_progress while the requirements are evaluated in the background, then completed or failed.
    status: Mapped[str] = mapped_column(String(20), default="in_progress")

    company: Mapped[Company] = relationship(back_populates="assessments")
    results: Mapped[list["AssessmentResult"]] = relationship(back_populates="assessment")
    documents: Mapped[list["AssessmentDocument"]] = relationship(
        back_populates="assessment",
        cascade="all, delete-orphan",
        order_by="AssessmentDocument.id",
    )

    @property
    def summary(self) -> str | None:
        """The report's written summary, built by code from the saved results (completed assessments only)."""
        from app.services.report import summary_for

        return summary_for(self)

    @property
    def summary_en(self) -> str | None:
        """The same summary in English, for the report in the English interface."""
        from app.services.report import summary_for

        return summary_for(self, "en")

    @property
    def next_steps(self) -> list:
        """Requirements for the stage after hiring advisors: shown in the report as next steps, never scored."""
        from app.services.report import next_steps

        return next_steps(object_session(self))

    @property
    def display_score(self) -> int | None:
        """overall_score as it is shown: a whole number, rounded half up as in app/services/scoring.py.

        Assessments saved before 2026-12-01 stored one decimal (80.9 is shown as 81); the database is not changed,
        and readiness_level is shown as stored (never recomputed from this value). Fraction(str(...)) reads the
        stored number as written, so 79.5 is exactly a half and rounds up to 80.
        """
        from app.services.scoring import round_half_up

        return None if self.overall_score is None else round_half_up(Fraction(str(self.overall_score)))

    @property
    def capped_by_critical_item(self) -> bool:
        """True when a critical requirement is Not Met or Insufficient Evidence, which caps the level at Low."""
        from app.services.scoring import score_results

        return score_results(self.results).capped_by_critical_item

    @property
    def critical_items(self) -> list:
        """The critical requirements that cap the level, with their status (the reason)."""
        from app.services.scoring import score_results

        return score_results(self.results).critical_items

    @property
    def group_scores(self) -> list:
        """The score of each score group, worked out from the saved results."""
        from app.services.scoring import score_results

        return score_results(self.results).groups


class AssessmentDocument(Base):
    """A document the company had uploaded when an assessment started, kept for that assessment's report.

    Starting a new analysis replaces the company's documents, so the report cannot read them later.
    """

    __tablename__ = "assessment_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    assessment_id: Mapped[int] = mapped_column(ForeignKey("assessments.id"), index=True)
    document_type: Mapped[str] = mapped_column(String(255))
    original_name: Mapped[str] = mapped_column(String(255))
    page_count: Mapped[int] = mapped_column(Integer)

    assessment: Mapped[Assessment] = relationship(back_populates="documents")


class AssessmentResult(Base):
    """Evaluation outcome for one checklist item within one assessment."""

    __tablename__ = "assessment_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    assessment_id: Mapped[int] = mapped_column(ForeignKey("assessments.id"), index=True)
    checklist_id: Mapped[str] = mapped_column(ForeignKey("requirements.checklist_id"))
    status: Mapped[str | None] = mapped_column(String(50))
    evidence: Mapped[str | None] = mapped_column(EncryptedText)
    gap: Mapped[str | None] = mapped_column(EncryptedText)
    recommendation: Mapped[str | None] = mapped_column(EncryptedText)
    # MODEL items only: the evaluator's prompt version, so results of different versions are never mixed.
    prompt_version: Mapped[str | None] = mapped_column(String(10))
    # The gap and recommendation in Arabic (app/ai/arabic.py for MODEL items, the rule engine for the
    # others), and the version of the Arabic texts. Null on assessments saved before the Arabic output.
    gap_ar: Mapped[str | None] = mapped_column(EncryptedText)
    recommendation_ar: Mapped[str | None] = mapped_column(EncryptedText)
    arabic_version: Mapped[str | None] = mapped_column(String(10))
    # Short Arabic title (at most 8 words) from data/short_titles.json, stored when the assessment ran so it never
    # changes afterwards (app/services/short_titles.py). Not company content: it summarizes the requirement.
    short_title_ar: Mapped[str | None] = mapped_column(Text)

    assessment: Mapped[Assessment] = relationship(back_populates="results")
    requirement: Mapped[Requirement] = relationship()
    elements: Mapped[list["AssessmentElement"]] = relationship(
        back_populates="result",
        cascade="all, delete-orphan",
        order_by="AssessmentElement.id",
    )

    # What the report shows next to the status, read from the requirement.
    @property
    def title(self) -> str | None:
        return self.requirement.condition_text

    @property
    def title_ar(self) -> str | None:
        from app.ai.arabic import item_title_ar  # the official Arabic text, translated once (data/arabic_texts.json)

        return item_title_ar(self.checklist_id)

    @property
    def status_ar(self) -> str | None:
        from app.ai.arabic import STATUS_AR

        return STATUS_AR.get(self.status)

    @property
    def short_title(self) -> str:
        """The stored short title; else the one in data/short_titles.json (assessments saved before short titles);
        else the beginning of the regulation text and "…"."""
        from app.services.short_titles import display_title, is_valid_short_title, short_title_for

        stored = self.short_title_ar if is_valid_short_title(self.short_title_ar) else short_title_for(self.checklist_id)
        return display_title(stored, self.title_ar or self.title, self.checklist_id)

    @property
    def reference(self) -> str | None:
        return self.requirement.reference

    @property
    def score_group(self) -> str | None:
        return self.requirement.score_group

    @property
    def is_critical(self) -> bool:
        return bool(self.requirement.is_critical)

    @property
    def severity(self) -> str | None:
        from app.services.scoring import severity_for

        return severity_for(self.status, self.is_critical)


class AssessmentElement(Base):
    """The AI evaluator's verdict on one element (paragraph) of a requirement's regulation text."""

    __tablename__ = "assessment_elements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    result_id: Mapped[int] = mapped_column(ForeignKey("assessment_results.id"), index=True)
    element_id: Mapped[str] = mapped_column(String(30))  # article reference, e.g. "59(3)"
    text: Mapped[str] = mapped_column(Text)
    # covered, partly, violated, missing, not_shown or not_applicable
    verdict: Mapped[str] = mapped_column(String(20))
    model_verdict: Mapped[str] = mapped_column(String(20))
    document: Mapped[str | None] = mapped_column(String(255))
    page: Mapped[int | None] = mapped_column(Integer)
    quote: Mapped[str | None] = mapped_column(EncryptedText)
    quote_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    note: Mapped[str | None] = mapped_column(EncryptedText)
    # The note in Arabic; null when it was not translated or the translation failed its checks (show the English).
    note_ar: Mapped[str | None] = mapped_column(EncryptedText)
    changed_by: Mapped[str | None] = mapped_column(String(20))

    result: Mapped[AssessmentResult] = relationship(back_populates="elements")

    @property
    def text_ar(self) -> str | None:
        """The official Arabic text of this regulation paragraph (data/arabic_texts.json), or None (show `text`)."""
        from app.ai.arabic import element_text_ar

        return element_text_ar(self.result.checklist_id, self.element_id)
