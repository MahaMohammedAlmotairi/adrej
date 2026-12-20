"""Arabic output for evaluation results, without changing the evaluation.

The model judges every requirement in English (the measured system, prompt v11.2). This module only adds an
Arabic version of the text a company reads, after the evaluation:

- Fixed text (item titles, regulation paragraphs, status labels) is translated once, offline, by
  scripts/build_arabic_texts.py and stored in data/arabic_texts.json.
- The model's one-sentence notes are translated when a company is evaluated (translate_notes).

Every translation must use the official Arabic terms in data/arabic_glossary.json, which were taken from the
CMA's official Arabic texts (Rules on the Offer of Securities and Continuing Obligations, Corporate Governance
Regulations, Listing Rules and the CMA Glossary of Defined Terms). check_translation() verifies each one in code:
numbers kept, official terms used. A translation that fails stays in English; no unchecked Arabic is shown.
"""
import json
import re
from functools import lru_cache
from pathlib import Path

from openai import OpenAIError

DATA = Path(__file__).resolve().parents[2] / "data"
ARABIC_VERSION = "ar1.2"

# Our own labels (not regulation text), approved by the team.
STATUS_AR = {
    "Met": "مستوفى",
    "Partially Met": "مستوفى جزئياً",
    "Not Met": "غير مستوفى",
    "Insufficient Evidence": "لا توجد أدلة كافية",
    "Not Applicable": "لا ينطبق",
    "Pending AI Review": "بانتظار التقييم",
}
VERDICT_AR = {
    "partly": "مستوفاة جزئياً",
    "violated": "غير مستوفاة",
    "missing": "غير مذكورة في المستند",
    "not_shown": "لم تظهر في الصفحات المرفوعة",
}

_DIACRITICS = re.compile(r"[ً-ْـ]")
_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


@lru_cache(maxsize=1)
def glossary() -> list[dict]:
    """Official terms, longest English term first (so 'extraordinary general assembly' wins over 'general assembly')."""
    terms = json.loads((DATA / "arabic_glossary.json").read_text(encoding="utf-8"))["terms"]
    return sorted(terms, key=lambda t: -len(t["en"]))


@lru_cache(maxsize=1)
def fixed_texts() -> dict:
    path = DATA / "arabic_texts.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"items": {}, "elements": {}}


def _norm_ar(text: str) -> str:
    text = _DIACRITICS.sub("", text).translate(_ARABIC_DIGITS)
    return re.sub("[إأآ]", "ا", text).replace("ة", "ه").replace("ى", "ي")


def _core(term: str) -> str:
    """The Arabic term without the definite article on any word, so prefixes (و ب ل لل) and the indefinite form
    of a term ('لجنة مراجعة' for 'لجنة المراجعة') still match. The words and their order must stay."""
    return " ".join(w[2:] if w.startswith("ال") and len(w) > 3 else w for w in _norm_ar(term).split())


def terms_in(english: str) -> list[dict]:
    """Glossary terms that appear in an English text, each counted once, longer terms first."""
    found, text = [], english
    for t in glossary():
        if not t.get("enforce", True):
            continue
        flags = 0 if t.get("case_sensitive") else re.IGNORECASE
        pattern = r"(?<![A-Za-z])" + re.escape(t["en"]) + r"(?:s|es)?(?![A-Za-z])"
        if re.search(pattern, text, flags):
            found.append(t)
            text = re.sub(pattern, " ", text, flags=flags)  # 'general assembly' inside a longer term is not counted
    return found


def check_translation(english: str, arabic: str) -> list[str]:
    """Problems with an Arabic translation; an empty list means it can be shown."""
    problems = []
    if not arabic or not re.search("[؀-ۿ]", arabic):
        return ["no Arabic text"]
    ar = _norm_ar(arabic)
    ar_core = _core(arabic)
    # Internal item codes (POL-01, CHK-020) are not numbers of the regulation and need not appear in the Arabic.
    for number in re.findall(r"\d+(?:\.\d+)?", re.sub(r"\b[A-Z]{2,4}-\d+\b", " ", english)):
        if not re.search(r"(?<!\d)" + re.escape(number) + r"(?!\d)", ar):
            problems.append(f"number {number} missing")
    for t in terms_in(english):
        options = [t["ar"], *t.get("also", [])]
        if not any(_core(o) in ar_core for o in options):
            problems.append(f'official term for "{t["en"]}" ({t["ar"]}) missing')
    return problems


def glossary_prompt(english_texts: list[str]) -> str:
    """The official terms the texts use, as lines for the translation prompt."""
    seen, lines = set(), []
    for text in english_texts:
        for t in terms_in(text):
            if t["en"] not in seen:
                seen.add(t["en"])
                lines.append(f'- {t["en"]} = {t["ar"]}')
    return "\n".join(lines) or "- (none)"


NOTES_PROMPT = """You translate short notes from an IPO readiness assessment of a Saudi company into formal Arabic, in the style of the Capital Market Authority's official Arabic regulations.

Rules:
1. Use EXACTLY the official Arabic term given for every English term in the list below. Never use another word for it.
2. Keep every number exactly as written, in Western digits (21, 5%, 12). Keep article and element references such as 65(a)(10) unchanged.
3. Keep quoted text from the company's documents unchanged, in its original language.
4. Translate the meaning only: add nothing, drop nothing, do not judge or soften.
5. Formal Modern Standard Arabic, as in the regulations; no colloquial words.

Official terms for these notes:
{terms}"""

NOTES_SCHEMA = {
    "type": "object",
    "properties": {"notes": {"type": "array", "items": {
        "type": "object",
        "properties": {"id": {"type": "string"}, "arabic": {"type": "string"}},
        "required": ["id", "arabic"], "additionalProperties": False}}},
    "required": ["notes"], "additionalProperties": False,
}


def translate_notes(client, notes: dict[str, str], model: str | None = None) -> dict[str, str]:
    """element id -> checked Arabic note. Notes whose translation fails a check are left out (shown in English)."""
    from app.ai.evaluator import DEFAULT_MODEL  # late import: evaluator imports nothing from here

    notes = {k: v for k, v in notes.items() if v}
    if not notes:
        return {}
    message = "\n".join(f"[{k}] {v}" for k, v in notes.items())
    response = client.responses.create(
        model=model or DEFAULT_MODEL,
        instructions=NOTES_PROMPT.format(terms=glossary_prompt(list(notes.values()))),
        input=message,
        reasoning={"effort": "low"},
        store=False,  # company content is confidential (docs/DECISIONS.md, Security and privacy)
        text={"format": {"type": "json_schema", "name": "notes", "schema": NOTES_SCHEMA, "strict": True}},
    )
    answer = {n["id"]: n["arabic"].strip() for n in json.loads(response.output_text)["notes"]}
    return {k: answer[k] for k in notes if k in answer and not check_translation(notes[k], answer[k])}


def element_text_ar(checklist_id: str, element_id: str) -> str | None:
    """The stored Arabic text of one regulation paragraph (keyed by item, since element ids repeat across items)."""
    entry = fixed_texts()["elements"].get(f"{checklist_id}|{element_id}")
    return entry["ar"] if entry else None


def item_title_ar(checklist_id: str) -> str | None:
    entry = fixed_texts()["items"].get(checklist_id)
    return entry["ar"] if entry else None


def arabic_gap(checklist_id: str, elements: list, notes_ar: dict[str, str]) -> str:
    """The gap list in Arabic, built like the English one (evaluator.py), from fixed text and checked notes.

    `elements` are the item's ElementResults; an element whose Arabic text or note is missing keeps its English.
    """
    lines = []
    for e in elements:
        if e.verdict not in VERDICT_AR:
            continue
        text = element_text_ar(checklist_id, e.id)
        note = notes_ar.get(e.id, e.note)
        lines.append(f"المادة {e.id} ({VERDICT_AR[e.verdict]}): {note} نص النظام: «{text or e.text}»")
    return "\n".join(lines)


def arabic_recommendation(status: str, gap_ids: list[str]) -> str:
    if status == "Insufficient Evidence":
        return "يُرجى تقديم المستندات التي تثبت استيفاء هذا المتطلب."
    if not gap_ids:
        return ""
    return "يُرجى تعديل المستندات أو استكمالها بما يحقق متطلبات: " + "، ".join(f"المادة {i}" for i in gap_ids) + "."


# What translate_notes can raise: the OpenAI call fails (OpenAIError: no connection, timeout, quota, bad key), or the
# reply is not the JSON the schema asks for (ValueError for bad JSON, KeyError for a missing field, TypeError or
# AttributeError for a wrong type, e.g. no output_text or a note that is not text). Any other exception is a bug and
# is not hidden here.
TRANSLATION_ERRORS = (OpenAIError, ValueError, KeyError, TypeError, AttributeError)


def arabic_result(client, checklist_id: str, result) -> dict:
    """Arabic fields for one evaluated item (an evaluator.ItemResult), to store next to the English ones.

    Never changes `result`. A translation that fails its checks, or an API error, leaves that text in English.
    Returns: title_ar, status_ar, gap_ar, recommendation_ar, and notes_ar (element id -> Arabic note).
    """
    gaps = [e for e in result.elements if e.verdict in VERDICT_AR]
    try:
        notes_ar = translate_notes(client, {e.id: e.note for e in gaps}) if gaps and result.status != "Met" else {}
    except TRANSLATION_ERRORS:  # the English is still there; never fail an evaluation over its translation
        notes_ar = {}
    return {
        "title_ar": item_title_ar(checklist_id),
        "status_ar": STATUS_AR.get(result.status),
        "gap_ar": arabic_gap(checklist_id, gaps, notes_ar) if result.gap else None,
        "recommendation_ar": arabic_recommendation(result.status, [e.id for e in gaps]) if result.recommendation else None,
        "notes_ar": notes_ar,
        "arabic_version": ARABIC_VERSION,
    }
