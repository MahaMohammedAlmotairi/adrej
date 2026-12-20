"""Readiness score: turns requirement statuses into group scores, an overall score and a level.

The rules are the team's scoring design (docs/DECISIONS.md, "Scoring"). The weights are Adrej's own
design, not official CMA weights.
"""

from collections.abc import Iterable
from dataclasses import dataclass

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
    # 0-100, or None when the group has nothing to score yet.
    score: float | None


@dataclass
class Score:
    overall: float | None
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
    """
    items = list(items)
    groups = []
    for group, weight in GROUP_WEIGHTS.items():
        scored = [i for i in items if i.score_group == group and i.status in STATUS_POINTS]
        earned = sum(STATUS_POINTS[i.status] for i in scored)
        score = round(earned / len(scored) * 100, 1) if scored else None
        groups.append(GroupScore(group, weight, earned, len(scored), score))

    critical = [i for i in items if i.is_critical and i.status in CAPPING_STATUSES]
    capped = bool(critical)
    counted = [g for g in groups if g.score is not None]
    if not counted:
        return Score(None, None, capped, groups, critical)

    total_weight = sum(g.weight for g in counted)
    overall = round(sum(g.score * g.weight for g in counted) / total_weight, 1)
    level = "Low" if capped else level_for(overall)
    return Score(overall, level, capped, groups, critical)


def score_results(results) -> Score:
    """Score a list of AssessmentResult rows using their requirement's group and critical flag."""
    return calculate_score(
        ScoredItem(r.requirement.score_group, bool(r.requirement.is_critical), r.status, r.checklist_id)
        for r in results
    )
