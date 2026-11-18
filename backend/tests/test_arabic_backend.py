"""Arabic texts written by the backend for the items the rule engine checks (run from backend/: python -m pytest)."""

import pandas as pd
import pytest

from app.ai.arabic import check_translation
from app.models import Company, Requirement
from app.services.rule_engine import DEFAULT_TEXTS_AR, evaluate_code, evaluate_doc
from scripts.import_checklist import CHECKLIST_PATH, SHEET_NAME


def test_missing_document_has_an_arabic_gap():
    requirement = Requirement(checklist_id="CHK-093", evaluated_by="DOC", evidence_document="commercial_registration")
    result = evaluate_doc(requirement, set())

    assert result.gap_ar == "لم يُرفع مستند «السجل التجاري»."
    assert result.recommendation_ar == "يُرجى رفع مستند «السجل التجاري» الخاص بالشركة."


def test_unanswered_profile_value_has_an_arabic_gap():
    requirement = Requirement(checklist_id="LR-01", evaluated_by="CODE", profile_field="expected_market_value",
                              operator="greater_than_or_equal", expected_value=300_000_000)
    result = evaluate_code(requirement, Company(name="x"))

    assert result.gap_ar == "لم تُدخَل القيمة السوقية المتوقعة في ملف الشركة."


def test_code_item_not_met_uses_the_arabic_default_texts():
    requirement = Requirement(checklist_id="LR-02", evaluated_by="CODE", profile_field="public_ownership_percentage",
                              operator="greater_than_or_equal", expected_value=30,
                              default_gap="below 30%", default_recommendation="increase the offer")
    result = evaluate_code(requirement, Company(name="x", public_ownership_percentage=20))

    assert (result.gap_ar, result.recommendation_ar) == DEFAULT_TEXTS_AR["LR-02"]


@pytest.mark.parametrize("checklist_id", sorted(DEFAULT_TEXTS_AR))
def test_arabic_default_texts_pass_the_translation_checks(checklist_id):
    """Same numbers and the CMA's official terms as the checklist's English (app/ai/arabic.py)."""
    sheet = pd.read_excel(CHECKLIST_PATH, sheet_name=SHEET_NAME, dtype=str).set_index("Checklist ID")
    gap_ar, recommendation_ar = DEFAULT_TEXTS_AR[checklist_id]

    assert check_translation(sheet.loc[checklist_id, "default_gap"], gap_ar) == []
    assert check_translation(sheet.loc[checklist_id, "default_recommendation"], recommendation_ar) == []
