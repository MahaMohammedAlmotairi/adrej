"""What the company's readiness report needs beyond the scores: a written summary and the next steps.

The summary is written by code from the saved results, never by the model, so it always matches the
numbers on the page. It exists in Arabic (the same status names as the results, app.ai.arabic.STATUS_AR) and in
English (the backend's status names), for the report in each interface language. Both count Not Met and
Insufficient Evidence apart and say the same thing.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.arabic import STATUS_AR
from app.models import Assessment, Requirement
from app.services.scoring import STATUS_POINTS, score_results


def format_number(value: float) -> str:
    """A score as stored: at most one decimal, no trailing ".0" (80.9 -> "80.9", 81.0 -> "81").

    The one format of the report summary and the PDF; the frontend's formatPercent writes the same.
    """
    fixed = f"{value:.1f}"
    return fixed[:-2] if fixed.endswith(".0") else fixed


GROUP_NAMES_AR = {
    "ELIGIBILITY": "الأهلية",
    "DOCS_GOVERNANCE": "المستندات النظامية والحوكمة",
    "POST_LISTING": "الجاهزية لما بعد الإدراج",
    "SUBMISSION": "الجاهزية للتعاقد مع المستشارين",
}
LEVEL_NAMES_AR = {"High": "مرتفع", "Medium": "متوسط", "Low": "منخفض"}
# The English interface's names (analysis-app/src/config/strings.en.ts, analysis.groups).
GROUP_NAMES_EN = {
    "ELIGIBILITY": "Eligibility",
    "DOCS_GOVERNANCE": "Constitutional Documents and Governance",
    "POST_LISTING": "Post-Listing Readiness",
    "SUBMISSION": "Readiness to Engage Advisors",
}

# Rows Adrej does not score because they come after the company hires its advisors (CLAUDE.md).
WITH_ADVISORS = "WITH_ADVISORS"


def summary_for(assessment: Assessment, language: str = "ar") -> str | None:
    """A short summary of a completed assessment, built from its saved results, in Arabic ("ar") or English ("en")."""
    if assessment.status != "completed" or assessment.overall_score is None:
        return None

    statuses = [r.status for r in assessment.results]
    scored = [s for s in statuses if s in STATUS_POINTS]
    met = statuses.count("Met")
    partly = statuses.count("Partially Met")
    not_met = statuses.count("Not Met")
    no_evidence = statuses.count("Insufficient Evidence")
    pending = statuses.count("Pending AI Review")
    high_gaps = sum(r.severity == "high" for r in assessment.results)

    score = score_results(assessment.results)
    counted = [g for g in score.groups if g.score is not None]
    best = max(counted, key=lambda g: g.score)
    worst = min(counted, key=lambda g: g.score)

    if language == "en":
        return _summary_en(assessment, scored, met, partly, not_met, no_evidence, pending, high_gaps, score, best, worst,
                           counted)

    level = LEVEL_NAMES_AR.get(assessment.readiness_level, assessment.readiness_level)
    lines = [
        f"درجة الجاهزية {format_number(assessment.overall_score)}% بمستوى {level}.",
        f"الشروط المقيّمة: {len(scored)}. المستوفاة: {met}، والمستوفاة جزئيًا: {partly}، وغير المستوفاة: {not_met}، والتي لا توجد لها أدلة كافية: {no_evidence}.",
    ]
    if len(counted) > 1 and best.score != worst.score:
        lines.append(
            f"أعلى المحاور: {GROUP_NAMES_AR[best.group]} ({format_number(best.score)}%)، "
            f"وأدناها: {GROUP_NAMES_AR[worst.group]} ({format_number(worst.score)}%)."
        )
    if high_gaps:
        lines.append(f"الفجوات عالية الأهمية: {high_gaps}، وتُعالج أولًا.")
    for item in score.critical_items:
        reason = f"حالته «{STATUS_AR[item.status]}»"
        if item.status == "Insufficient Evidence":
            reason += "، فتأكد من رفع المستند الصحيح"
        lines.append(f"المستوى محدود بـ«منخفض» لأن الشرط الحرج {item.checklist_id} {reason}.")
    if pending:
        lines.append(f"شروط لم تُقيَّم بعد ولم تدخل في الدرجة: {pending}.")
    return " ".join(lines)


def _summary_en(assessment, scored, met, partly, not_met, no_evidence, pending, high_gaps, score, best, worst,
                counted) -> str:
    """The English summary: the same sentences as the Arabic one, in the same order."""
    lines = [
        f"Readiness score {format_number(assessment.overall_score)}%, {assessment.readiness_level} level.",
        (f"Requirements assessed: {len(scored)}. Met: {met}, Partially Met: {partly}, Not Met: {not_met}, "
         f"Insufficient Evidence: {no_evidence}."),
    ]
    if len(counted) > 1 and best.score != worst.score:
        lines.append(
            f"Highest axis: {GROUP_NAMES_EN[best.group]} ({format_number(best.score)}%); "
            f"lowest: {GROUP_NAMES_EN[worst.group]} ({format_number(worst.score)}%)."
        )
    if high_gaps:
        lines.append(f"High-priority gaps: {high_gaps}, to be addressed first.")
    for item in score.critical_items:
        if item.status == "Insufficient Evidence":
            reason = "has “Insufficient Evidence” (check that the right document was uploaded)"
        else:
            reason = f"is “{item.status}”"
        lines.append(f"The level is capped at “Low” because critical requirement {item.checklist_id} {reason}.")
    if pending:
        lines.append(f"Requirements not yet assessed and not in the score: {pending}.")
    return " ".join(lines)


def next_steps(db: Session) -> list[Requirement]:
    """The requirements for the stage after the company hires its advisors: listed, never scored."""
    return list(db.scalars(
        select(Requirement).where(Requirement.required_at == WITH_ADVISORS).order_by(Requirement.checklist_id)
    ))
