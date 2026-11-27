"""What the company's readiness report needs beyond the scores: a written summary and the next steps.

The summary is written by code from the saved results, never by the model, so it always matches the
numbers on the page. It uses the same Arabic status names as the results (app.ai.arabic.STATUS_AR), and counts Not
Met and Insufficient Evidence apart.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.arabic import STATUS_AR
from app.models import Assessment, Requirement
from app.services.scoring import STATUS_POINTS, score_results

GROUP_NAMES_AR = {
    "ELIGIBILITY": "الأهلية",
    "DOCS_GOVERNANCE": "المستندات النظامية والحوكمة",
    "POST_LISTING": "الجاهزية لما بعد الإدراج",
    "SUBMISSION": "الجاهزية للتعاقد مع المستشارين",
}
LEVEL_NAMES_AR = {"High": "مرتفع", "Medium": "متوسط", "Low": "منخفض"}

# Rows Adrej does not score because they come after the company hires its advisors (CLAUDE.md).
WITH_ADVISORS = "WITH_ADVISORS"


def summary_for(assessment: Assessment) -> str | None:
    """A short Arabic summary of a completed assessment, built from its saved results."""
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

    level = LEVEL_NAMES_AR.get(assessment.readiness_level, assessment.readiness_level)
    lines = [
        f"درجة الجاهزية {assessment.overall_score:g}% بمستوى {level}.",
        f"الشروط المقيّمة: {len(scored)}. المستوفاة: {met}، والمستوفاة جزئيًا: {partly}، وغير المستوفاة: {not_met}، والتي لا توجد لها أدلة كافية: {no_evidence}.",
    ]
    if len(counted) > 1 and best.score != worst.score:
        lines.append(
            f"أعلى المحاور: {GROUP_NAMES_AR[best.group]} ({best.score:g}%)، "
            f"وأدناها: {GROUP_NAMES_AR[worst.group]} ({worst.score:g}%)."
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


def next_steps(db: Session) -> list[Requirement]:
    """The requirements for the stage after the company hires its advisors: listed, never scored."""
    return list(db.scalars(
        select(Requirement).where(Requirement.required_at == WITH_ADVISORS).order_by(Requirement.checklist_id)
    ))
