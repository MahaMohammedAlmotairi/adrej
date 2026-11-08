"""Run a readiness assessment: evaluate every scored requirement and save the results."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Assessment, AssessmentResult, Company, Document, Requirement
from app.services.rule_engine import RuleResult, evaluate_rule
from app.services.scoring import score_results

# MODEL requirements wait for the AI evaluator, which is connected in a later step.
PENDING_AI = "Pending AI Review"


class IncompleteProfileError(Exception):
    def __init__(self, missing_fields: list[str]):
        super().__init__("The company profile is not complete.")
        self.missing_fields = missing_fields


def run_assessment(db: Session, company: Company) -> Assessment:
    """Evaluate every requirement that is not INFO, save one result per requirement, and score them.

    Raises IncompleteProfileError when the profile questions are not all answered.
    """
    if not company.profile_complete:
        raise IncompleteProfileError(company.missing_profile_fields)

    uploaded_types = set(
        db.scalars(select(Document.document_type).where(Document.company_id == company.id))
    )
    requirements = db.scalars(
        select(Requirement)
        .where(Requirement.evaluated_by != "INFO")
        .order_by(Requirement.checklist_id)
    )

    assessment = Assessment(company_id=company.id)
    for requirement in requirements:
        result = evaluate_rule(requirement, company, uploaded_types) or RuleResult(PENDING_AI)
        assessment.results.append(
            AssessmentResult(
                checklist_id=requirement.checklist_id,
                requirement=requirement,
                status=result.status,
                evidence=result.evidence,
                gap=result.gap,
                recommendation=result.recommendation,
            )
        )

    score = score_results(assessment.results)
    assessment.overall_score = score.overall
    assessment.readiness_level = score.level

    db.add(assessment)
    db.commit()
    return assessment
