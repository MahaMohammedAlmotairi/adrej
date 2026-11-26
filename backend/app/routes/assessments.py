"""Readiness assessments of the signed-in user's company."""

from fastapi import APIRouter, BackgroundTasks, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.auth_models import User
from app.database import get_db, get_session_factory
from app.models import Assessment
from app.schemas import AssessmentOut, AssessmentSummaryOut
from app.services import assessment as assessment_service
from app.services.auth import auth_error, get_current_user, require_policy_consent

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
    assessment = db.get(Assessment, assessment_id)
    if assessment is None or assessment.company_id != user.company_id:
        raise auth_error(status.HTTP_404_NOT_FOUND, "not_found", "Assessment not found.")
    # Only after the ownership check, so another company's id still gets 404, never decryption_failed.
    for result in assessment.results:
        result.elements  # noqa: B018  (loads and decrypts them now)
    return assessment
