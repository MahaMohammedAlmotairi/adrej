"""Run a readiness assessment: evaluate every scored requirement and save the results."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Assessment, AssessmentElement, AssessmentResult, Company, Requirement
from app.services.ai_evaluation import PENDING_AI, AIResult, evaluate_model_requirements
from app.services.rule_engine import evaluate_rule
from app.services.scoring import score_results

__all__ = ["PENDING_AI", "IncompleteProfileError", "run_assessment"]


class IncompleteProfileError(Exception):
    def __init__(self, missing_fields: list[str]):
        super().__init__("The company profile is not complete.")
        self.missing_fields = missing_fields


def run_assessment(db: Session, company: Company) -> Assessment:
    """Evaluate every requirement that is not INFO, save one result per requirement, and score them.

    The rule engine handles CODE and DOC requirements and applicability; MODEL requirements
    go to the AI evaluator. Raises IncompleteProfileError when the profile questions are
    not all answered.
    """
    if not company.profile_complete:
        raise IncompleteProfileError(company.missing_profile_fields)

    uploaded_types = {document.document_type for document in company.documents}
    requirements = list(db.scalars(
        select(Requirement)
        .where(Requirement.evaluated_by != "INFO")
        .order_by(Requirement.checklist_id)
    ))

    results = {r.checklist_id: evaluate_rule(r, company, uploaded_types) for r in requirements}
    for_ai = [r for r in requirements if results[r.checklist_id] is None]
    results.update(evaluate_model_requirements(for_ai, company.documents))

    assessment = Assessment(company_id=company.id)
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
                prompt_version=result.prompt_version if ai else None,
                elements=[AssessmentElement(**element) for element in result.elements] if ai else [],
            )
        )

    score = score_results(assessment.results)
    assessment.overall_score = score.overall
    assessment.readiness_level = score.level

    db.add(assessment)
    db.commit()
    return assessment
