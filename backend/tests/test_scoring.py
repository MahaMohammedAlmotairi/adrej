"""Unit tests for the readiness score (run from backend/: python -m pytest)."""

from app.services.scoring import ScoredItem, calculate_score, severity_for


def item(group, status, critical=False):
    return ScoredItem(score_group=group, is_critical=critical, status=status)


def groups_by_name(score):
    return {g.group: g for g in score.groups}


def test_points_met_1_partially_met_half_others_zero():
    score = calculate_score([
        item("ELIGIBILITY", "Met"),
        item("ELIGIBILITY", "Partially Met"),
        item("ELIGIBILITY", "Not Met"),
        item("ELIGIBILITY", "Insufficient Evidence"),
    ])
    eligibility = groups_by_name(score)["ELIGIBILITY"]
    assert eligibility.earned == 1.5
    assert eligibility.scoreable == 4
    assert eligibility.score == 37.5


def test_overall_is_the_weighted_sum_of_the_groups():
    score = calculate_score([
        item("ELIGIBILITY", "Met"),          # 100 x 35
        item("DOCS_GOVERNANCE", "Not Met"),  #   0 x 25
        item("POST_LISTING", "Met"),         # 100 x 20
        item("SUBMISSION", "Partially Met"), #  50 x 20
    ])
    assert score.overall == 65.0
    assert score.level == "Medium"


def test_not_applicable_and_pending_items_are_not_scored():
    score = calculate_score([
        item("ELIGIBILITY", "Met"),
        item("ELIGIBILITY", "Not Applicable"),
        item("ELIGIBILITY", "Pending AI Review"),
    ])
    assert groups_by_name(score)["ELIGIBILITY"].scoreable == 1
    assert score.overall == 100.0


def test_empty_group_is_left_out_and_weights_are_scaled():
    score = calculate_score([item("ELIGIBILITY", "Met"), item("SUBMISSION", "Not Met")])

    assert groups_by_name(score)["POST_LISTING"].score is None
    assert score.overall == round(100 * 35 / 55, 1)


def test_levels_use_80_and_50_thresholds():
    assert calculate_score([item("ELIGIBILITY", "Met")] * 4 + [item("ELIGIBILITY", "Not Met")]).level == "High"
    assert calculate_score([item("ELIGIBILITY", "Met"), item("ELIGIBILITY", "Not Met")]).level == "Medium"
    assert calculate_score([item("ELIGIBILITY", "Met")] + [item("ELIGIBILITY", "Not Met")] * 2).level == "Low"


def test_level_is_read_from_the_stored_one_decimal_score():
    # 199 of 250 = 79.6: stored and shown as 79.6, so Medium (never rounded up to 80).
    score = calculate_score([item("ELIGIBILITY", "Met")] * 199 + [item("ELIGIBILITY", "Not Met")] * 51)
    assert (score.overall, score.level) == (79.6, "Medium")


def test_critical_item_not_met_caps_level_at_low():
    score = calculate_score([item("ELIGIBILITY", "Met")] * 9 + [item("ELIGIBILITY", "Not Met", critical=True)])

    assert score.overall == 90.0
    assert score.capped_by_critical_item is True
    assert score.level == "Low"


def test_critical_item_without_evidence_also_caps_level_at_low():
    score = calculate_score([item("ELIGIBILITY", "Met")] * 9 + [item("ELIGIBILITY", "Insufficient Evidence", critical=True)])

    assert score.level == "Low"
    assert [i.status for i in score.critical_items] == ["Insufficient Evidence"]


def test_critical_item_partially_met_does_not_cap():
    score = calculate_score([item("ELIGIBILITY", "Met")] * 9 + [item("ELIGIBILITY", "Partially Met", critical=True)])

    assert score.capped_by_critical_item is False
    assert score.level == "High"


def test_nothing_to_score_gives_no_score():
    score = calculate_score([item("ELIGIBILITY", "Pending AI Review")])

    assert score.overall is None
    assert score.level is None


def test_severity_of_a_gap():
    assert severity_for("Not Met", is_critical=False) == "high"
    assert severity_for("Insufficient Evidence", is_critical=True) == "high"
    assert severity_for("Partially Met", is_critical=False) == "medium"
    assert severity_for("Insufficient Evidence", is_critical=False) == "medium"
    assert severity_for("Met", is_critical=True) is None
    assert severity_for("Not Applicable", is_critical=False) is None
    assert severity_for("Pending AI Review", is_critical=True) is None
