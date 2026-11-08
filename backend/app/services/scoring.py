"""Readiness score: turns requirement statuses into group scores, an overall score and a level.

The rules are the team's scoring design (CLAUDE.md, "Scoring"). The weights are Adrej's own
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


@dataclass
class ScoredItem:
    score_group: str | None
    is_critical: bool
    status: str | None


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
    is Not Met caps the level at Low whatever the percentage.
    """
    items = list(items)
    groups = []
    for group, weight in GROUP_WEIGHTS.items():
        scored = [i for i in items if i.score_group == group and i.status in STATUS_POINTS]
        earned = sum(STATUS_POINTS[i.status] for i in scored)
        score = round(earned / len(scored) * 100, 1) if scored else None
        groups.append(GroupScore(group, weight, earned, len(scored), score))

    capped = any(i.is_critical and i.status == "Not Met" for i in items)
    counted = [g for g in groups if g.score is not None]
    if not counted:
        return Score(overall=None, level=None, capped_by_critical_item=capped, groups=groups)

    total_weight = sum(g.weight for g in counted)
    overall = round(sum(g.score * g.weight for g in counted) / total_weight, 1)
    level = "Low" if capped else level_for(overall)
    return Score(overall=overall, level=level, capped_by_critical_item=capped, groups=groups)


def score_results(results) -> Score:
    """Score a list of AssessmentResult rows using their requirement's group and critical flag."""
    return calculate_score(
        ScoredItem(r.requirement.score_group, bool(r.requirement.is_critical), r.status) for r in results
    )
