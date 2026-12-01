"""Readiness score: turns requirement statuses into group scores, an overall score and a level.

The rules are the team's scoring design (CLAUDE.md, "Scoring"). The weights are Adrej's own
design, not official CMA weights.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction

# Points per status. Statuses not listed here (Not Applicable, Pending AI Review) are not scored.
STATUS_POINTS = {
    "Met": 1.0,
    "Partially Met": 0.5,
    "Not Met": 0.0,
    "Insufficient Evidence": 0.0,
}

# Weight of each score group in the overall score, as a percentage.
GROUP_WEIGHTS = {
    "ELIGIBILITY": 35,
    "DOCS_GOVERNANCE": 25,
    "POST_LISTING": 20,
    "SUBMISSION": 20,
}

HIGH_THRESHOLD = 80
MEDIUM_THRESHOLD = 50

# A critical item with one of these statuses caps the level at Low: not met, or no proof that it is met.
CAPPING_STATUSES = {"Not Met", "Insufficient Evidence"}


@dataclass
class ScoredItem:
    score_group: str | None
    is_critical: bool
    status: str | None
    checklist_id: str = ""


@dataclass
class GroupScore:
    group: str
    weight: int
    earned: float
    scoreable: int
    # 0-100 as a whole number (rounded half up), or None when the group has nothing to score yet.
    score: int | None


@dataclass
class Score:
    # 0-100 as a whole number (rounded half up); the level is read from this rounded value.
    overall: int | None
    level: str | None
    capped_by_critical_item: bool
    groups: list[GroupScore]
    # The critical items that cap the level, so the report can say why.
    critical_items: list[ScoredItem]


def severity_for(status: str | None, is_critical: bool) -> str | None:
    """How serious a gap is, for the report: high, medium, or None when the item is not a gap.

    High: a critical item that is not Met, or any item that is Not Met. Medium: Partially Met
    or Insufficient Evidence. Met, Not Applicable and Pending AI Review are not gaps.
    """
    if status not in STATUS_POINTS or status == "Met":
        return None
    if is_critical or status == "Not Met":
        return "high"
    return "medium"


def round_half_up(value: Fraction) -> int:
    """82.5 -> 83 (Python's round() would give 82: it rounds halves to the even number)."""
    exact = Decimal(value.numerator) / Decimal(value.denominator)
    return int(exact.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def level_for(score: float) -> str:
    if score >= HIGH_THRESHOLD:
        return "High"
    if score >= MEDIUM_THRESHOLD:
        return "Medium"
    return "Low"


def calculate_score(items: Iterable[ScoredItem]) -> Score:
    """Group score = earned points / scoreable items. Overall = weighted sum of the group scores.

    Groups with nothing to score are left out and the other weights are scaled up, so a
    company is not marked down for a group that does not apply to it. A critical item that
    is Not Met or Insufficient Evidence caps the level at Low whatever the percentage.

    Every score is worked out exactly (fractions, no float error) and rounded ONCE, half up, to a whole
    number at the end: the overall comes from the exact group scores, not from the rounded ones, so the
    rounded group scores may not add up exactly to the rounded overall. The level is read from the
    rounded overall, so a score shown as 80% is always High (unless capped).
    """
    items = list(items)
    groups = []
    exact = {}
    for group, weight in GROUP_WEIGHTS.items():
        scored = [i for i in items if i.score_group == group and i.status in STATUS_POINTS]
        earned = sum(STATUS_POINTS[i.status] for i in scored)
        if scored:
            exact[group] = Fraction(earned) / len(scored) * 100
        score = round_half_up(exact[group]) if scored else None
        groups.append(GroupScore(group, weight, earned, len(scored), score))

    critical = [i for i in items if i.is_critical and i.status in CAPPING_STATUSES]
    capped = bool(critical)
    if not exact:
        return Score(None, None, capped, groups, critical)

    total_weight = sum(GROUP_WEIGHTS[g] for g in exact)
    overall = round_half_up(sum(score * GROUP_WEIGHTS[g] for g, score in exact.items()) / total_weight)
    level = "Low" if capped else level_for(overall)
    return Score(overall, level, capped, groups, critical)


def score_results(results) -> Score:
    """Score a list of AssessmentResult rows using their requirement's group and critical flag."""
    return calculate_score(
        ScoredItem(r.requirement.score_group, bool(r.requirement.is_critical), r.status, r.checklist_id)
        for r in results
    )
