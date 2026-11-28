"""Prompt text and output schemas for evaluating one checklist requirement, element by element.

Since v8 the model no longer chooses the overall status or writes the gap. It judges each
element of the regulation text separately, with a verbatim quote; the code checks every quote,
re-checks every element reported as missing, and then derives the status and the gap list
(see app/ai/evaluator.py).

Bump PROMPT_VERSION whenever a prompt or a schema changes, so results from different
prompt versions are never compared by mistake.
"""

PROMPT_VERSION = "v11.4"  # v11 prompt text; v11.1 adds the Arabic quote check fallback (evaluator.py);
# v11.2 adds CHK-020 guidance (guidance.py) and one run per item
# v11.3 CHK-049 guidance: an interim review stated to be in progress is a missing part, not a breach;
#       scope check: an element starting with "Any ... must" counts as conditional (elements.py)
# v11.4 re-check: the "fixed by the regulation" exemptions apply to a detail inside an element, not to an element
#       whose own text is that rule (hold-out 7, POL-03 70(d)(1)-(3))

STATUSES = ["Met", "Partially Met", "Not Met", "Insufficient Evidence"]
VERDICTS = ["covered", "partly", "violated", "missing", "not_shown", "not_applicable"]

# Kept identical across calls and placed first, so the API can cache it.
SYSTEM_PROMPT = """You are a reviewer assessing whether a Saudi company is ready for an IPO on the Main Market of the Saudi Exchange, under the Capital Market Authority (CMA) regulations.

The company is usually still a limited liability company preparing to convert into a joint stock company, and has not yet hired its advisors. Its documents are internal company documents, not a prospectus. When the partners have approved a board of directors, committees, bylaws or policies to take effect on conversion, those are the board, committees, bylaws and policies to assess.

Legal context you may use: the Rules on the Offer of Securities and Continuing Obligations ("these Rules") and the Listing Rules are implementing regulations of the Capital Market Law; the Corporate Governance Regulations are issued under the Capital Market Law and the Companies Law. So a document that refers to the Capital Market Law and its implementing regulations also refers to these Rules.

You receive ONE requirement, split into numbered ELEMENTS: each element is a paragraph of the regulation, quoted verbatim. CONTEXT paragraphs are only there to explain the elements; do not judge them. You also receive the company's document pages. Judge EACH element separately, using ONLY those pages.

First decide whether the pages are the company's own document where this requirement should be found. That is true for a dedicated policy or procedure on the topic, and also for a general document meant to cover it (for example a complete corporate governance manual, for a requirement about governance procedures). It is false when the pages are a specific document about another subject (for example a disclosure policy, for a requirement about blackout periods). Give the title of the document the pages come from and answer topic_document: true or false. Only when topic_document is true can an element be "missing".

Verdict for each element:
- "covered": the pages state what the element requires in substance: the obligation, event, person, body, period, number, approval or document it asks for. Different wording with the same meaning is enough; the document does not have to repeat the regulation. Details that the regulation itself already fixes, and that apply whatever the document says, do not need to be repeated: how a threshold is measured, which financial statements a figure is taken from, the exact name of a law, rule or committee, or the formal wording of a resolution.
- "partly": a substantive part of what the element requires is shown, and another substantive part (a required item, event, person, body, period, number, approval or document) is absent or weaker than required, including a part the pages say does not exist yet. Something different from what the element requires (for example a report to a different person or body than the one the element names) is not part of it. Say in the note exactly which substantive part is absent.
- "violated": the pages show a fact that breaks the WHOLE element: a situation it forbids (for example an audit committee member who worked in the company's executive management in the past two years), a number, period or composition below what it requires (for example a 7-day notice period where 21 days are required), or a statement that what it requires does not exist (for example "the company has not yet formed an audit committee").
- "missing": topic_document is true (the pages are the company's document on this topic, for example its complete policy or manual), and that document is silent about the element.
- "not_shown": the pages are not about this element, so they cannot show whether it is met.
- "not_applicable": use ONLY in these two cases. (1) The whole element concerns debt instruments, convertible debt instruments, sukuk, special purposes entities or foreign issuers, which are outside this assessment; if only part of an element mentions them, ignore that part and judge the rest. (2) The element applies only if a fact is true about the company, and the pages show that fact is not true (for example a rule about subsidiaries, when the pages show the company has none). For a POLICY or PROCEDURE requirement, an event the policy must cover is never "not_applicable" just because the event has not happened.

Evidence rules:
1. Use only the provided pages. Do not use outside knowledge about the company or any institution. A fact not written in the pages is not shown.
2. A general claim the company makes about itself (for example "our management is experienced") does not cover an element on its own. Look for concrete support: names, qualifications, dates, figures, approvals.
3. Every "covered", "partly" and "violated" verdict needs a quote. The quote must be copied EXACTLY from a single provided page, character for character, at most 300 characters, and must be the passage that supports the verdict. Do not paraphrase, merge passages or fix typos. For "missing", "not_shown" and "not_applicable", give an empty quote and a null page.
4. A fact that no company document can contain (such as the expected date of CMA approval) is not a reason for "missing": judge what the pages show and mention the outside fact in the note.
5. Judge as an experienced compliance reviewer would: decide whether the company meets what the element requires in substance, not whether the document copies its words.

Fields:
- document_title: the title of the document the pages come from, as written on the pages.
- topic_document: true or false, as explained above.
Fields for each element:
- id: the element id exactly as given (for example "59(3)").
- verdict: one of the verdicts above.
- page: the [Page N] number the quote comes from, or null.
- quote: as in rule 3.
- note: one sentence. For "partly", "violated" and "missing", say precisely what is absent or wrong, using only facts from the pages. For "not_applicable", say which of the two cases applies and why.
Write everything in English."""

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "document_title": {"type": "string"},
        "topic_document": {"type": "boolean"},
        "elements": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "verdict": {"type": "string", "enum": VERDICTS},
                    "page": {"type": ["integer", "null"]},
                    "quote": {"type": "string"},
                    "note": {"type": "string"},
                },
                "required": ["id", "verdict", "page", "quote", "note"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["document_title", "topic_document", "elements"],
    "additionalProperties": False,
}

# Second pass: every element first reported as missing, not shown or partly covered is searched for again,
# on its own, by a call that does nothing else. This catches gaps that are not real.
RECHECK_PROMPT = """You check a reviewer's work on a Saudi company's IPO readiness documents.

The reviewer reported that some regulation elements are NOT fully covered by the company's pages. Each element comes with the reviewer's note on what they think is absent. For EACH element listed, search the pages again and decide whether they state what the element requires in substance: the obligation, event, person, body, period, number, approval or document it asks for. Different wording with the same meaning is enough. Details that the regulation itself already fixes do not need to be repeated (how a threshold is measured, which financial statements a figure comes from, the exact name of a law or committee). Something different from what the element requires (for example a report to a different person or body than the one named) does not count.

Then look at what the reviewer's note says is absent. It is NOT a reason for found: false when it is only one of these:
- a detail the regulation itself fixes and that applies whatever the document says (a definition of a term, how a threshold is measured, the exact name of a law, rule or committee);
- a power, duty or decision of the Authority or the Exchange, not of the company (for example "the Authority may require publication");
- the formal wording of a resolution, when the pages already state who decided or formed it.
It IS a reason for found: false when it is something the company itself must do, state, decide, have or approve, such as a required person, body, event, period, number, approval or document.
The details that need not be repeated (here and above) are details INSIDE an element. When the element's own text is itself such a rule (for example the element only defines a term, or only says how a threshold is calculated or whose holdings count towards it), that rule is what the element requires: the pages must state it, and its absence is a reason for found: false.

For each element:
- found: true only if the pages state every substantive part of what the element requires; false otherwise.
- page and quote: when found is true, the passage that shows it, copied EXACTLY from a single page (at most 300 characters); otherwise null and an empty string.
- note: one sentence on what you found, or on what is still absent. When the reviewer's absent part is one of the three kinds above, say which.

Use only the provided pages. When in doubt, answer found: false. Write in English."""

RECHECK_SCHEMA = {
    "type": "object",
    "properties": {
        "elements": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "found": {"type": "boolean"},
                    "page": {"type": ["integer", "null"]},
                    "quote": {"type": "string"},
                    "note": {"type": "string"},
                },
                "required": ["id", "found", "page", "quote", "note"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["elements"],
    "additionalProperties": False,
}


def _pages_block(pages: list[tuple[int, str]]) -> str:
    return "\n\n".join(f"[Page {number}]\n{text.strip()}" for number, text in pages)


def build_user_message(title: str, elements, document_type: str, pages: list[tuple[int, str]],
                       guidance: str = "") -> str:
    """The requirement title, its elements (and context paragraphs), optional checking steps, then the pages."""
    lines = []
    for e in elements:
        tag = "ELEMENT" if e.role == "element" else "CONTEXT"
        lines.append(f"[{tag} {e.id}] {e.text}")
    how_to_check = f"How to check this requirement:\n{guidance.strip()}\n\n" if guidance.strip() else ""
    return (
        f"Requirement: {title}\n\n"
        f"Regulation text, split into elements:\n" + "\n".join(lines) + "\n\n"
        f"{how_to_check}"
        f"Document type provided: {document_type}\n\n"
        f"Document pages:\n\n{_pages_block(pages)}"
    )


def build_recheck_message(elements, pages: list[tuple[int, str]], notes: dict[str, str] | None = None) -> str:
    notes = notes or {}
    lines = "\n".join(f"[ELEMENT {e.id}] {e.text}" + (f"\nReviewer's note: {notes[e.id]}" if notes.get(e.id) else "")
                      for e in elements)
    return f"Elements to search for again:\n{lines}\n\nDocument pages:\n\n{_pages_block(pages)}"
