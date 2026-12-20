"""Checking guidance sent with some requirements, the same text the test sets were run with.

Since prompt v8 the guidance only helps the model read the facts (counting, dates); the model judges each
element and the code derives the status, so no guidance names a status.

The backend passes guidance_for(checklist_id) as evaluate_requirement's guidance argument, so real
assessments send exactly what the hold-out tests sent. Changing this text is a system change: rerun the
development set and treat the hold-outs as used (docs/DECISIONS.md, "AI evaluation method").
"""

GUIDANCE = {
    "CHK-020": "List every approval the pages mention (for example of the conversion, the bylaws, the offering or an employee share plan) and check whether any of them is stated to be pending, proposed or awaiting a general assembly.",
    "CHK-047":"Find the year the company started its current main activity, and check whether anything shows a change of main activity or a long stop since then.",
    "CHK-049": "Find the end date of the latest audited financial year and the expected date of approval. If they are more than six months apart, the element needs interim financial statements reviewed by the auditor; figures stated to be neither audited nor reviewed break it. Interim statements whose auditor review the pages say is still in progress are a part not yet shown, not a breach.",
    "CG-01": "Count independent directors as non-executive. Use the list of directors (the current board, or the board approved to take office on conversion).",
    "CG-02": "The required number is the greater of two and one third of the board size, rounded up (a board of 7 needs 3). Count only the directors described as independent in the list of directors.",
}


def guidance_for(checklist_id: str) -> str:
    """The guidance for one checklist row, or "" when the row has none."""
    return GUIDANCE.get(checklist_id, "")
