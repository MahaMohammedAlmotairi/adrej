"""Rule engine: decides applicability and evaluates CODE and DOC requirements.

MODEL requirements are evaluated by the AI evaluator (app/ai), not here.
INFO requirements are never evaluated.
"""

from dataclasses import dataclass

from app.models import Company, Requirement

MET = "Met"
NOT_MET = "Not Met"
INSUFFICIENT = "Insufficient Evidence"
NOT_APPLICABLE = "Not Applicable"


@dataclass
class RuleResult:
    status: str
    evidence: str | None = None
    gap: str | None = None
    recommendation: str | None = None


def label(name: str) -> str:
    """Turn a column name such as expected_market_value into readable text."""
    return name.replace("_", " ")


def format_number(value: float) -> str:
    return f"{value:,.0f}" if float(value).is_integer() else f"{value:,}"


def company_value(company: Company, field: str, item: str):
    """Read a company profile field named in the checklist, with a clear error for typos."""
    if not hasattr(Company, field):
        raise ValueError(f"{item}: the company profile has no field named {field!r}")
    return getattr(company, field)


def is_applicable(requirement: Requirement, company: Company) -> bool:
    """A requirement with applies_if only applies when the company answered yes."""
    if requirement.applies_if is None:
        return True
    return bool(company_value(company, requirement.applies_if, requirement.checklist_id))


def evaluate_code(requirement: Requirement, company: Company) -> RuleResult:
    """Compare a company profile value with the requirement's threshold."""
    field = requirement.profile_field
    value = company_value(company, field, requirement.checklist_id)
    if value is None:
        return RuleResult(
            INSUFFICIENT,
            gap=f"The company profile has no {label(field)}.",
            recommendation=f"Enter the {label(field)} in the company profile.",
        )

    if requirement.operator == "greater_than_or_equal":
        passed = value >= requirement.expected_value
    elif requirement.operator == "equals":
        passed = value == requirement.expected_value
    else:
        raise ValueError(f"{requirement.checklist_id}: unsupported operator {requirement.operator!r}")

    evidence = f"Company input: {label(field)} = {format_number(value)}"
    if passed:
        return RuleResult(MET, evidence=evidence)
    return RuleResult(
        NOT_MET,
        evidence=evidence,
        gap=requirement.default_gap,
        recommendation=requirement.default_recommendation,
    )


def evaluate_doc(requirement: Requirement, uploaded_types: set[str]) -> RuleResult:
    """Met when the company uploaded at least one document of the required type."""
    doc_type = requirement.evidence_document
    if doc_type in uploaded_types:
        return RuleResult(MET, evidence=f'A "{label(doc_type)}" document was uploaded.')
    return RuleResult(
        INSUFFICIENT,
        gap=f'No "{label(doc_type)}" document was uploaded.',
        recommendation=f'Upload the company\'s "{label(doc_type)}" document.',
    )


def evaluate_rule(
    requirement: Requirement, company: Company, uploaded_types: set[str]
) -> RuleResult | None:
    """Return the rule result, or None when the AI evaluator (MODEL) or nobody (INFO) handles it."""
    if requirement.evaluated_by == "INFO":
        return None
    if not is_applicable(requirement, company):
        return RuleResult(NOT_APPLICABLE)
    if requirement.evaluated_by == "CODE":
        return evaluate_code(requirement, company)
    if requirement.evaluated_by == "DOC":
        return evaluate_doc(requirement, uploaded_types)
    return None
