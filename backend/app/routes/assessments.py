"""Readiness assessments of the signed-in user's company."""

import logging
from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, Depends, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.auth_models import User
from app.database import get_db, get_session_factory
from app.models import Assessment
from app.schemas import AssessmentOut, AssessmentSummaryOut
from app.services import assessment as assessment_service
from app.services.auth import auth_error, get_current_user, require_policy_consent
from app.services.report_pdf import (
    ReportEngineError,
    ascii_filename,
    build_report_html,
    render_pdf,
    report_filename,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/assessments", tags=["assessments"])


@router.post("", response_model=AssessmentOut, status_code=status.HTTP_202_ACCEPTED)
def create_assessment(
    background: BackgroundTasks,
    user: User = Depends(require_policy_consent),
    db: Session = Depends(get_db),
    session_factory: sessionmaker = Depends(get_session_factory),
) -> Assessment:
    """Start evaluating the company's readiness with its current profile answers and uploaded documents.

    Answers at once with status in_progress; the evaluation runs in the background. Poll
    GET /assessments/{id} until the status is completed (or failed). Needs the current policy
    accepted (403 policy_not_accepted), because it sends the documents' text to the AI model.
    """
    try:
        assessment = assessment_service.start_assessment(db, user.company)
    except assessment_service.IncompleteProfileError as exc:
        raise auth_error(
            status.HTTP_409_CONFLICT,
            "company_incomplete",
            "Answer all the profile questions before starting an assessment.",
            missing_fields=exc.missing_fields,
        )
    except assessment_service.AssessmentInProgressError as exc:
        raise auth_error(
            status.HTTP_409_CONFLICT,
            "assessment_in_progress",
            "An assessment of this company is already in progress.",
            assessment_id=exc.assessment_id,
        )
    background.add_task(assessment_service.complete_in_background, session_factory, assessment.id)
    return assessment


@router.get("", response_model=list[AssessmentSummaryOut])
def list_assessments(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[Assessment]:
    """The company's assessments, newest first (the history page and the latest result)."""
    return list(db.scalars(
        select(Assessment)
        .where(Assessment.company_id == user.company_id)
        .order_by(Assessment.created_at.desc(), Assessment.id.desc())
    ))


@router.get("/{assessment_id}", response_model=AssessmentOut)
def get_assessment(
    assessment_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Assessment:
    """Return one of the company's assessments with all its results.

    The results and their elements are loaded here, not lazily while the response is built: their texts are
    encrypted (app/services/crypto.py), and a DecryptionError raised during serialization would be wrapped in a
    ResponseValidationError and answered as a bare 500 instead of 500 decryption_failed.
    """
    return _owned_assessment(db, assessment_id, user)


@router.get(
    "/{assessment_id}/report.pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}, "description": "The readiness report as a PDF file."}},
)
def download_report(
    assessment_id: int,
    lang: Literal["ar", "en"] = "ar",
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """The readiness report of one of the company's completed assessments, as a PDF made on the server.

    `lang` is the interface language: "ar" (default) gives the Arabic report, "en" the English one (any other value
    is 422).

    404 for another company's assessment (checked before anything is read), 409 report_not_ready while it is not
    completed, 503 report_engine_unavailable when Chromium is not installed (`playwright install chromium`).
    The PDF is made in memory and sent; it is never stored, and nothing of its content is logged.
    """
    assessment = _owned_assessment(db, assessment_id, user)
    if assessment.status != assessment_service.COMPLETED or assessment.overall_score is None:
        raise auth_error(status.HTTP_409_CONFLICT, "report_not_ready", "The assessment is not completed yet.")
    report_html = build_report_html(assessment, user.company.name, language=lang)
    try:
        pdf = render_pdf(report_html)
    except ReportEngineError as exc:
        logger.error("PDF engine unavailable: %s", exc)
        raise auth_error(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "report_engine_unavailable",
            "The PDF report cannot be generated on this server (run: playwright install chromium).",
        )
    filename = report_filename(user.company.name, assessment.created_at, lang)
    disposition = (
        f'attachment; filename="{ascii_filename(assessment.id, assessment.created_at)}"; '
        f"filename*=UTF-8''{quote(filename, safe='')}"
    )
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": disposition, "Cache-Control": "no-store"},
    )


def _owned_assessment(db: Session, assessment_id: int, user: User) -> Assessment:
    """One of the user's company's assessments with its results and elements loaded, or 404.

    The results are loaded here, after the ownership check (another company's id gets 404, never
    decryption_failed), not lazily while a response is built: their texts are encrypted
    (app/services/crypto.py), and a DecryptionError raised during serialization would be wrapped in a
    ResponseValidationError and answered as a bare 500 instead of 500 decryption_failed.
    """
    assessment = db.get(Assessment, assessment_id)
    if assessment is None or assessment.company_id != user.company_id:
        raise auth_error(status.HTTP_404_NOT_FOUND, "not_found", "Assessment not found.")
    for result in assessment.results:
        result.elements  # noqa: B018  (loads and decrypts them now)
    return assessment
