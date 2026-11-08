"""Readiness assessments of the signed-in user's company."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.auth_models import User
from app.database import get_db
from app.models import Assessment
from app.schemas import AssessmentOut
from app.services import assessment as assessment_service
from app.services.auth import auth_error, get_current_user

router = APIRouter(prefix="/assessments", tags=["assessments"])


@router.post("", response_model=AssessmentOut, status_code=status.HTTP_201_CREATED)
def create_assessment(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Assessment:
    """Evaluate the company's readiness with its current profile answers and uploaded documents."""
    try:
        return assessment_service.run_assessment(db, user.company)
    except assessment_service.IncompleteProfileError as exc:
        raise auth_error(
            status.HTTP_409_CONFLICT,
            "company_incomplete",
            "Answer all the profile questions before starting an assessment.",
            missing_fields=exc.missing_fields,
        )


@router.get("/{assessment_id}", response_model=AssessmentOut)
def get_assessment(
    assessment_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Assessment:
    """Return one of the company's assessments with all its results."""
    assessment = db.get(Assessment, assessment_id)
    if assessment is None or assessment.company_id != user.company_id:
        raise auth_error(status.HTTP_404_NOT_FOUND, "not_found", "Assessment not found.")
    return assessment
