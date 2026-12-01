"""Run a readiness assessment: evaluate every scored requirement and save the results.

An assessment is created as in_progress and answered at once; the evaluation (several
minutes with the AI evaluator) then runs in the background and sets it to completed, or
to failed if anything goes wrong. The frontend polls GET /assessments/{id} meanwhile.
"""

import logging

from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from app.models import Assessment, AssessmentDocument, AssessmentElement, AssessmentResult, Company, Requirement
from app.services.ai_evaluation import PENDING_AI, AIResult, evaluate_model_requirements
from app.services.rule_engine import evaluate_rule
from app.services.scoring import score_results
from app.services.short_titles import short_title_for

__all__ = [
    "PENDING_AI", "IN_PROGRESS", "COMPLETED", "FAILED",
    "IncompleteProfileError", "AssessmentInProgressError",
    "start_assessment", "complete_assessment", "complete_in_background", "run_assessment",
    "fail_unfinished_assessments",
]

logger = logging.getLogger(__name__)

# Assessment.status values (the same words the frontend uses).
IN_PROGRESS = "in_progress"
COMPLETED = "completed"
FAILED = "failed"


class IncompleteProfileError(Exception):
    def __init__(self, missing_fields: list[str]):
        super().__init__("The company profile is not complete.")
        self.missing_fields = missing_fields


class AssessmentInProgressError(Exception):
    def __init__(self, assessment_id: int):
        super().__init__("An assessment of this company is already in progress.")
        self.assessment_id = assessment_id


def start_assessment(db: Session, company: Company) -> Assessment:
    """Create an in_progress assessment, or raise when the company cannot start one now.

    Raises IncompleteProfileError when the profile questions are not all answered, and
    AssessmentInProgressError when another assessment of the company is still running.
    """
    if not company.profile_complete:
        raise IncompleteProfileError(company.missing_profile_fields)
    running = db.scalar(
        select(Assessment.id).where(Assessment.company_id == company.id, Assessment.status == IN_PROGRESS)
    )
    if running is not None:
        raise AssessmentInProgressError(running)

    assessment = Assessment(company_id=company.id, status=IN_PROGRESS)
    # The report lists the documents this assessment was run on, even after new uploads replace them.
    assessment.documents = [
        AssessmentDocument(document_type=d.document_type, original_name=d.original_name, page_count=len(d.pages))
        for d in company.documents
    ]
    db.add(assessment)
    db.commit()
    return assessment


def complete_assessment(db: Session, assessment: Assessment) -> None:
    """Evaluate every requirement that is not INFO, save one result per requirement, and score them.

    The rule engine handles CODE and DOC requirements and applicability; MODEL requirements
    go to the AI evaluator.
    """
    company = assessment.company
    uploaded_types = {document.document_type for document in company.documents}
    requirements = list(db.scalars(
        select(Requirement)
        .where(Requirement.evaluated_by != "INFO")
        .order_by(Requirement.checklist_id)
    ))

    results = {r.checklist_id: evaluate_rule(r, company, uploaded_types) for r in requirements}
    for_ai = [r for r in requirements if results[r.checklist_id] is None]
    results.update(evaluate_model_requirements(for_ai, company.documents))

    for requirement in requirements:
        result = results[requirement.checklist_id]
        ai = isinstance(result, AIResult)
        assessment.results.append(
            AssessmentResult(
                checklist_id=requirement.checklist_id,
                requirement=requirement,
                status=result.status,
                evidence=result.evidence,
                gap=result.gap,
                recommendation=result.recommendation,
                gap_ar=result.gap_ar,
                recommendation_ar=result.recommendation_ar,
                prompt_version=result.prompt_version if ai else None,
                arabic_version=result.arabic_version if ai else None,
                short_title_ar=short_title_for(requirement.checklist_id),
                elements=[AssessmentElement(**element) for element in result.elements] if ai else [],
            )
        )

    score = score_results(assessment.results)
    assessment.overall_score = score.overall
    assessment.readiness_level = score.level
    assessment.status = COMPLETED
    db.commit()


def complete_in_background(session_factory: sessionmaker, assessment_id: int) -> None:
    """Background task: complete the assessment in its own session; mark it failed on any error."""
    with session_factory() as db:
        try:
            complete_assessment(db, db.get(Assessment, assessment_id))
        # Broad on purpose: the last line of defence of a background task, which has no caller to raise to.
        # Expected errors are caught specifically before this point; anything else is logged with its traceback
        # (server log only, never stored or sent to the user) and the assessment is marked failed.
        except Exception:
            logger.exception("Assessment %s failed.", assessment_id)
            db.rollback()
            db.get(Assessment, assessment_id).status = FAILED
            db.commit()


def run_assessment(db: Session, company: Company) -> Assessment:
    """Start and complete an assessment in one go (for scripts and tests)."""
    assessment = start_assessment(db, company)
    complete_assessment(db, assessment)
    return assessment


def fail_unfinished_assessments(db: Session) -> int:
    """Mark as failed the assessments a server stop left in_progress: nothing will finish them."""
    count = db.execute(
        update(Assessment).where(Assessment.status == IN_PROGRESS).values(status=FAILED)
    ).rowcount
    db.commit()
    if count:
        logger.warning("Marked %d unfinished assessment(s) as failed.", count)
    return count
