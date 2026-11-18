"""Rule engine: decides applicability and evaluates CODE and DOC requirements.

MODEL requirements are evaluated by the AI evaluator (app/ai), not here.
INFO requirements are never evaluated.
"""

from dataclasses import dataclass

from app.models import Company, Requirement
from app.services.document_types import name_ar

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
    # The same gap and recommendation in Arabic, for the Arabic report.
    gap_ar: str | None = None
    recommendation_ar: str | None = None


def label(name: str) -> str:
    """Turn a column name such as expected_market_value into readable text."""
    return name.replace("_", " ")


# Profile fields compared by CODE rows, as the profile form names them (analysis-app strings.ts).
PROFILE_FIELDS_AR = {
    "expected_market_value": "القيمة السوقية المتوقعة",
    "public_ownership_percentage": "نسبة الأسهم المطروحة للجمهور",
}

# The checklist's default_gap / default_recommendation of the CODE rows, in Arabic, with the CMA's official
# terms (data/arabic_glossary.json, checked with app.ai.arabic.check_translation in tests/test_arabic_backend.py).
DEFAULT_TEXTS_AR = {
    "LR-01": (
        "القيمة السوقية الإجمالية المتوقعة للأسهم عند الإدراج أقل من 300 مليون ريال.",
        "يُرجى مراجعة تقييم الطرح مع المستشار المالي. تجيز المادة 7(و) من قواعد الإدراج للسوق، بعد موافقة الهيئة، "
        "قبول قيمة أقل إذا اقتنعت بوجود سوق ذات سيولة كافية.",
    ),
    "LR-02": (
        "لا يبلغ الطرح المخطط له نسبة 30% من ملكية الجمهور لفئة الأسهم عند الإدراج.",
        "يُرجى زيادة حجم الطرح المخطط له بحيث لا تقل ملكية الجمهور عن 30% من فئة الأسهم عند الإدراج.",
    ),
}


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
            gap_ar=f"لم تُدخَل {PROFILE_FIELDS_AR.get(field, label(field))} في ملف الشركة.",
            recommendation_ar=f"يُرجى إدخال {PROFILE_FIELDS_AR.get(field, label(field))} في ملف الشركة.",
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
    gap_ar, recommendation_ar = DEFAULT_TEXTS_AR.get(requirement.checklist_id, (None, None))
    return RuleResult(
        NOT_MET,
        evidence=evidence,
        gap=requirement.default_gap,
        recommendation=requirement.default_recommendation,
        gap_ar=gap_ar if requirement.default_gap else None,
        recommendation_ar=recommendation_ar if requirement.default_recommendation else None,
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
        gap_ar=f"لم يُرفع مستند «{name_ar(doc_type)}».",
        recommendation_ar=f"يُرجى رفع مستند «{name_ar(doc_type)}» الخاص بالشركة.",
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
