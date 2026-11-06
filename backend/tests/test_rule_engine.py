"""Unit tests for the rule engine (run from backend/: python -m pytest)."""

import pytest

from app.models import Company, Requirement
from app.services.rule_engine import (
    INSUFFICIENT,
    MET,
    NOT_APPLICABLE,
    NOT_MET,
    evaluate_rule,
)

MARKET_VALUE_RULE = Requirement(
    checklist_id="LR-01",
    evaluated_by="CODE",
    profile_field="expected_market_value",
    operator="greater_than_or_equal",
    expected_value=300_000_000,
    default_gap="Below SR 300 million.",
    default_recommendation="Review the valuation.",
)
CR_RULE = Requirement(
    checklist_id="CHK-DOC", evaluated_by="DOC", evidence_document="commercial_registration"
)


def company(**fields) -> Company:
    return Company(name="Test", **fields)


def test_code_missing_value_is_insufficient_evidence():
    result = evaluate_rule(MARKET_VALUE_RULE, company(), set())
    assert result.status == INSUFFICIENT


def test_code_value_above_threshold_is_met():
    result = evaluate_rule(MARKET_VALUE_RULE, company(expected_market_value=450_000_000), set())
    assert result.status == MET
    assert result.evidence == "Company input: expected market value = 450,000,000"


def test_code_value_on_threshold_is_met():
    result = evaluate_rule(MARKET_VALUE_RULE, company(expected_market_value=300_000_000), set())
    assert result.status == MET


def test_code_value_below_threshold_is_not_met_with_gap():
    result = evaluate_rule(MARKET_VALUE_RULE, company(expected_market_value=250_000_000), set())
    assert result.status == NOT_MET
    assert result.gap == "Below SR 300 million."
    assert result.recommendation == "Review the valuation."


def test_doc_uploaded_is_met():
    result = evaluate_rule(CR_RULE, company(), {"commercial_registration"})
    assert result.status == MET


def test_doc_missing_is_insufficient_evidence():
    result = evaluate_rule(CR_RULE, company(), {"financial_statements"})
    assert result.status == INSUFFICIENT


def test_conditional_requirement_not_applicable_when_company_says_no():
    rule = Requirement(checklist_id="CHK-205", evaluated_by="MODEL", applies_if="has_employee_share_plan")
    result = evaluate_rule(rule, company(has_employee_share_plan=False), set())
    assert result.status == NOT_APPLICABLE


def test_conditional_model_requirement_goes_to_ai_when_company_says_yes():
    rule = Requirement(checklist_id="CHK-205", evaluated_by="MODEL", applies_if="has_employee_share_plan")
    assert evaluate_rule(rule, company(has_employee_share_plan=True), set()) is None


def test_info_requirement_is_not_evaluated():
    rule = Requirement(checklist_id="CHK-001", evaluated_by="INFO")
    assert evaluate_rule(rule, company(), set()) is None


def test_unknown_profile_field_raises_clear_error():
    rule = Requirement(
        checklist_id="LR-XX", evaluated_by="CODE", profile_field="typo_field",
        operator="greater_than_or_equal", expected_value=1,
    )
    with pytest.raises(ValueError, match="typo_field"):
        evaluate_rule(rule, company(), set())
