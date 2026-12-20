"""Split a checklist row's regulation text into the elements the model judges one by one.

A row's `regulation_text` (checklist v8) holds one line per regulation paragraph:
    "<Regulation name>, Article <ref>: <verbatim text>"
Each paragraph without sub-paragraphs is one element. A paragraph that only introduces
its sub-paragraphs ("... the following:") is shown to the model as context, not judged.

The few exceptions are listed by hand below, each with its reason, so the split stays
deterministic and can be reviewed line by line against the regulation.
"""

import re
from dataclasses import dataclass

LINE = re.compile(r"^(?P<reg>[^,]+), Article (?P<ref>\d+(?:\([a-z0-9]+\))*): (?P<text>.*)$")

# Lead-in paragraphs that carry an obligation of their own, so they are judged as elements too.
LEAD_IN_IS_ELEMENT = {
    ("POL-01", "66(a)"): "states when interim and annual statements must be disclosed (on approval, before publication)",
    ("CG-08", "73"): "requires the internal audit unit, at least one internal auditor, recommended by and responsible "
                     "to the audit committee",
    ("CG-09", "81"): "requires the Board to develop the complaints and reporting procedures themselves",
    ("CG-10", "83"): "requires the Board to establish the professional conduct policy itself",
}

# Paragraphs whose sub-paragraphs only define a term used in the paragraph: judged as one element.
DEFINITION_LISTS = {
    ("CHK-050", "23(6)"): "(a) to (c) define 'material restructuring'",
}

# Paragraphs that grant a permission and impose nothing: shown as context, not judged.
PERMISSIONS = {
    ("CG-08", "71(b)"): "the company MAY use external entities; it is not required to",
}

# Words that mark an element (or part of one) as outside Adrej's scope: Saudi LLCs offering shares
# on the Main Market (docs/DECISIONS.md, Scope: no debt instruments, special purposes entities or foreign issuers).
OUT_OF_SCOPE = re.compile(r"debt instrument|sukuk|special purposes? entit|foreign issuer", re.I)
# Words that make an element conditional on a fact about the company.
CONDITIONAL = re.compile(r"\b(if|where|in case|unless|as applicable|when)\b", re.I)
# An element that starts with "Any <thing> ... must" applies only if such a thing exists (LR-04 6(b), v11.3).
IMPLICIT_CONDITION = re.compile(r"^\s*any\b", re.I)


# Parts of an element that only apply to out-of-scope issuers or instruments. They are removed from the text the
# model sees (and from the gap), so the model is not asked to judge them. Each pattern removes one kind of clause.
SCOPE_CLAUSES = [
    re.compile(r"\s*(?:In case where|Where|In case)[^.]*?\bspecial purposes? entit[^.]*\.(?=\s|$)", re.I),  # whole SPE sentences
    re.compile(r",? and in case the issuer is a special purposes entity,[^;]*", re.I),                     # 65(a)(5) SPE clause
    re.compile(r",? or under any regulations applicable to a foreign issuer[^;,]*?(?= including|;|$)", re.I), # 65(a)(15) foreign issuer
    re.compile(r" or significantly affect an issuer.s ability to meet its commitments in respect of listed debt instruments",
               re.I),                                                                                    # 64(a) debt instruments
]


def strip_out_of_scope(text: str) -> str:
    for pattern in SCOPE_CLAUSES:
        text = pattern.sub("", text)
    return re.sub(r"\s{2,}", " ", text).strip()


@dataclass
class Element:
    id: str            # article reference, e.g. "59(3)"
    text: str          # verbatim regulation text (definition lists merged in)
    role: str          # "element" (judged) or "context" (shown, not judged)
    conditional: bool  # the text makes it depend on a fact about the company
    scope_terms: bool  # the text mentions instruments or entities outside Adrej's scope


def _children(ref: str, refs: list[str]) -> list[str]:
    return [r for r in refs if r != ref and r.startswith(ref) and r[len(ref)] == "("]


def split_elements(checklist_id: str, regulation_text: str) -> list[Element]:
    lines = []
    for raw in (regulation_text or "").split("\n"):
        m = LINE.match(raw.strip())
        if m:
            lines.append(m.groupdict())
    refs = [l["ref"] for l in lines]
    merged_into = {}
    for (cid, parent), _ in DEFINITION_LISTS.items():
        if cid == checklist_id:
            for child in _children(parent, refs):
                merged_into[child] = parent
    out = []
    for l in lines:
        ref, text = l["ref"], l["text"]
        if ref in merged_into:
            continue
        kids = _children(ref, refs)
        if (checklist_id, ref) in DEFINITION_LISTS:
            text = text + " " + " ".join(f"{k[len(ref):]} {x['text']}" for k in kids for x in lines if x["ref"] == k)
            kids = []
        if (checklist_id, ref) in PERMISSIONS:
            role = "context"
        elif kids and (checklist_id, ref) not in LEAD_IN_IS_ELEMENT:
            role = "context"
        else:
            role = "element"
        if role == "element":
            text = strip_out_of_scope(text) or text
        # decided on the text the model sees: an element whose only out-of-scope part was removed is fully in scope
        out.append(Element(ref, text, role, bool(CONDITIONAL.search(text) or IMPLICIT_CONDITION.match(text)), bool(OUT_OF_SCOPE.search(text))))
    return out
