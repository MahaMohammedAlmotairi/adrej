"""Unit tests for the readiness score (run from backend/: python -m pytest)."""

from fractions import Fraction

from app.services.scoring import ScoredItem, calculate_score, round_half_up, severity_for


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
    assert eligibility.score == 38  # 37.5 rounded half up


def test_overall_is_the_weighted_sum_of_the_groups():
    score = calculate_score([
        item("ELIGIBILITY", "Met"),          # 100 x 35
        item("DOCS_GOVERNANCE", "Not Met"),  #   0 x 25
        item("POST_LISTING", "Met"),         # 100 x 20
        item("SUBMISSION", "Partially Met"), #  50 x 20
    ])
    assert score.overall == 65
    assert score.level == "Medium"


def test_not_applicable_and_pending_items_are_not_scored():
    score = calculate_score([
        item("ELIGIBILITY", "Met"),
        item("ELIGIBILITY", "Not Applicable"),
        item("ELIGIBILITY", "Pending AI Review"),
    ])
    assert groups_by_name(score)["ELIGIBILITY"].scoreable == 1
    assert score.overall == 100


def test_empty_group_is_left_out_and_weights_are_scaled():
    score = calculate_score([item("ELIGIBILITY", "Met"), item("SUBMISSION", "Not Met")])

    assert groups_by_name(score)["POST_LISTING"].score is None
    assert score.overall == 64  # 100 x 35 / 55 = 63.64


def test_levels_use_80_and_50_thresholds():
    assert calculate_score([item("ELIGIBILITY", "Met")] * 4 + [item("ELIGIBILITY", "Not Met")]).level == "High"
    assert calculate_score([item("ELIGIBILITY", "Met"), item("ELIGIBILITY", "Not Met")]).level == "Medium"
    assert calculate_score([item("ELIGIBILITY", "Met")] + [item("ELIGIBILITY", "Not Met")] * 2).level == "Low"


def test_critical_item_not_met_caps_level_at_low():
    score = calculate_score([item("ELIGIBILITY", "Met")] * 9 + [item("ELIGIBILITY", "Not Met", critical=True)])

    assert score.overall == 90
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


def test_round_half_up_not_bankers_rounding():
    assert round(82.5) == 82  # Python's round(): half to even, the rule we must NOT use
    assert round_half_up(Fraction(165, 2)) == 83
    assert round_half_up(Fraction(125, 2)) == 63
    assert round_half_up(Fraction(1649, 20)) == 82  # 82.45
    assert round_half_up(Fraction(0)) == 0
    assert round_half_up(Fraction(100)) == 100


def test_scores_are_whole_numbers_rounded_half_up():
    # 33 of 40 = 82.5 -> 83 (round() would give 82).
    score = calculate_score([item("ELIGIBILITY", "Met")] * 33 + [item("ELIGIBILITY", "Not Met")] * 7)
    assert groups_by_name(score)["ELIGIBILITY"].score == 83
    assert score.overall == 83
    assert isinstance(score.overall, int)
    # 5 of 8 = 62.5 -> 63 (round() would give 62).
    assert calculate_score([item("SUBMISSION", "Met")] * 5 + [item("SUBMISSION", "Not Met")] * 3).overall == 63


def test_overall_is_rounded_once_from_the_exact_group_scores():
    # ELIGIBILITY 2/3 = 66.67, SUBMISSION 1/3 = 33.33. Exact overall (66.67 x 35 + 33.33 x 20) / 55 = 54.55 -> 55.
    score = calculate_score([item("ELIGIBILITY", "Met")] * 2 + [item("ELIGIBILITY", "Not Met")]
                            + [item("SUBMISSION", "Met")] + [item("SUBMISSION", "Not Met")] * 2)
    assert [groups_by_name(score)[g].score for g in ("ELIGIBILITY", "SUBMISSION")] == [67, 33]
    assert score.overall == 55


def test_level_follows_the_rounded_score():
    # 159 of 200 = 79.5 -> 80: shown as 80%, so the level is High, never Medium.
    high = calculate_score([item("ELIGIBILITY", "Met")] * 159 + [item("ELIGIBILITY", "Not Met")] * 41)
    assert (high.overall, high.level) == (80, "High")
    # 99 of 200 = 49.5 -> 50: Medium.
    medium = calculate_score([item("ELIGIBILITY", "Met")] * 99 + [item("ELIGIBILITY", "Not Met")] * 101)
    assert (medium.overall, medium.level) == (50, "Medium")
    # 79.4 -> 79: Medium.
    below = calculate_score([item("ELIGIBILITY", "Met")] * 397 + [item("ELIGIBILITY", "Not Met")] * 103)
    assert (below.overall, below.level) == (79, "Medium")
