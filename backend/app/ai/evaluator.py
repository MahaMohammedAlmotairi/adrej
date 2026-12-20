"""Evaluate one checklist requirement against a set of document pages, element by element.

1. The model judges each element of the regulation text (app/ai/elements.py) with a verbatim quote.
2. Every quote is searched for, word for word, in the pages it was given. A verdict whose quote is
   not found is not trusted: the element counts as "not_shown". This is the guard against invented evidence.
3. "missing" is accepted only when the model says the pages are the company's document on the topic; otherwise
   silence proves nothing and the element counts as "not_shown" (topic check).
3b. "not_applicable" is accepted only where the element's own text allows it (outside-scope instruments,
   or a condition), and never for a policy's events unless the element is about out-of-scope instruments.
4. Every element reported as missing, not shown or partly covered is searched for again by a second call.
   If that call finds it with a verified quote, the element counts as covered. This is the guard against
   gaps that are not real.
5. The status and the gap list are then derived by code, from the elements. The gap list quotes the
   regulation, so no gap can name a requirement that is not in the regulation.
"""

import json
import re
import unicodedata
from dataclasses import dataclass, field

from openai import OpenAI

from app.ai.elements import Element
from app.ai.prompts import (OUTPUT_SCHEMA, PROMPT_VERSION, RECHECK_PROMPT, RECHECK_SCHEMA, SYSTEM_PROMPT,
                            build_recheck_message, build_user_message)

# Decided 2026-11-07 (docs/DECISIONS.md): gpt-6.1-sol at effort medium passed the Munjid criteria and scored 25/25 on Barqan;
# gpt-6-luna scored 88% there. Change only together with a new test run.
DEFAULT_MODEL = "gpt-6.1-sol"
DEFAULT_EFFORT = "medium"

# USD per 1M tokens: (input, cached input, output). Standard tier, short context.
# Source: OpenAI API pricing page, October 2026. Update if prices change.
PRICES = {
    "gpt-6-luna": (0.10, 0.01, 0.50),
    "gpt-6.1-sol": (2.00, 0.10, 10.00),
    "gpt-6-astra": (10.00, 1.00, 50.00),
    # Anthropic Claude Platform pricing page, November 2026 (cache hits as "cached input").
    "claude-sonnet-5-5": (2.00, 0.10, 10.00),
    "claude-opus-5-5": (4.00, 0.20, 20.00),
    # Claude Fable 5.2 (released 2026-11-09): Anthropic's most capable model on the public API.
    "claude-fable-5-2": (8.00, 0.20, 40.00),
}

# Claude models think before the JSON answer; the limit covers thinking and the answer together.
CLAUDE_MAX_TOKENS = 32000


def is_claude(model: str) -> bool:
    return model.startswith("claude")


def make_client(model: str):
    """The API client for a model: Anthropic for claude-* (ANTHROPIC_API_KEY), OpenAI otherwise (OPENAI_API_KEY)."""
    if is_claude(model):
        import anthropic
        return anthropic.Anthropic(max_retries=8)
    from openai import OpenAI as _OpenAI
    return _OpenAI()

INSUFFICIENT = "Insufficient Evidence"
NEEDS_QUOTE = {"covered", "partly", "violated"}
RECHECK = {"missing", "not_shown", "partly"}


@dataclass
class ElementResult:
    id: str
    text: str
    model_verdict: str       # what the first call answered
    verdict: str             # after the quote check, the scope check and the re-check
    page: int | None
    quote: str
    quote_verified: bool
    note: str
    changed_by: str = ""     # "quote check", "scope check", "topic check" or "re-check" when the verdict was changed


@dataclass
class ItemResult:
    status: str                  # derived by code from the elements
    model_status: str            # the status the first call's verdicts alone would give
    evidence_page: int | None    # first verified quote (for the summary row)
    evidence_quote: str
    quote_verified: bool
    downgraded: bool             # True when a quote check changed at least one element
    reasoning: str
    gap: str
    recommendation: str
    model: str
    elements: list[ElementResult] = field(default_factory=list)
    prompt_version: str = PROMPT_VERSION
    input_tokens: int = 0
    cached_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    notes: list[str] = field(default_factory=list)


def normalize(text: str) -> str:
    """Make quote matching robust to PDF artefacts: Unicode forms, curly quotes, dashes, spacing, case."""
    text = unicodedata.normalize("NFKC", text)
    text = text.translate(str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"',
                                         "–": "-", "—": "-", "­": ""}))
    return re.sub(r"\s+", " ", text).strip().lower()


def _parts(quote: str) -> list[str]:
    """A quote split into passages: on line breaks and between sentences."""
    parts = re.split(r"\n+|(?<=[.;:])\s+(?=[A-Z0-9(])", quote)
    return [normalize(p) for p in parts if normalize(p)]


ARABIC = re.compile(r"[\u0600-\u06FF]")
# Letters that Arabic PDF extraction splits, merges or reorders: every alef form and the alef maksura are compared
# as one letter class removed from the skeleton, and tatweel and diacritics (marks) are dropped.
_ALEFS = str.maketrans("", "", "\u0627\u0623\u0625\u0622\u0671\u0649\u0640")
MIN_SEGMENT, MIN_LONGEST, MIN_SHARE = 4, 15, 0.8
# A segment is a run of Arabic letters and spaces, or a run of Latin letters: extraction keeps the order inside
# such a run and may move whole runs around digits, brackets, punctuation and line breaks.
SEGMENT = re.compile(r"[\u0621-\u064A\u064B-\u065F\u0670-\u06D3 ]+|[A-Za-z]+")


def _skeleton(text: str) -> str:
    """Letters only: no spaces, digits, punctuation, brackets, marks or alef forms."""
    return _skeleton_map(text)[0]


def _skeleton_map(text: str) -> tuple[str, list[int]]:
    """The skeleton, and for each of its letters the position of that letter in the NFKC text."""
    text = unicodedata.normalize("NFKC", text).lower()
    letters, where = [], []
    for i, ch in enumerate(text):
        if ch.translate(_ALEFS) and unicodedata.category(ch).startswith("L"):
            letters.append(ch)
            where.append(i)
    return "".join(letters), where


NUMBER_WINDOW = 20  # characters around the neighbouring text in which a quoted number or negation must appear
# Negation words carry the meaning of a sentence but almost vanish from the letter skeleton ("لا" + "ال" reads
# like the prefix "لل"), so each one must also appear as a word near its neighbouring text.
NEGATIONS = {"لا", "لم", "لن", "ليس", "ليست", "غير", "عدم", "دون", "بدون"}


def _arabic_match(quote: str, page_text: str) -> bool:
    """Fallback for Arabic quotes, which PDF text extraction reorders around digits, brackets, punctuation and
    left-to-right words. The quote is cut at every such character into segments (SEGMENT); each segment of 4
    letters or more must appear, letter for letter, in the page's letter skeleton. The longest segment must have 15 letters
    or more, the matched segments must hold at least 80% of the quote's letters, and every number in the quote
    must appear on the page close to the text next to it in the quote, so a quote cannot be assembled from short
    common fragments or carry a wrong figure."""
    segments = [_skeleton(x) for x in SEGMENT.findall(unicodedata.normalize("NFKC", quote))]
    segments = [x for x in segments if x]
    total = sum(len(x) for x in segments)
    kept = [x for x in segments if len(x) >= MIN_SEGMENT]
    if not kept or max(len(x) for x in kept) < MIN_LONGEST:
        return False
    page, where = _skeleton_map(page_text)
    if not all(x in page for x in kept) or sum(len(x) for x in kept) < MIN_SHARE * total:
        return False
    # Every number must sit near the text it belongs to: within NUMBER_WINDOW characters of an occurrence of
    # the nearest segment (4 letters or more) before or after it in the quote.
    raw = unicodedata.normalize("NFKC", page_text).lower()
    tokens = re.findall(r"\d+|" + SEGMENT.pattern, unicodedata.normalize("NFKC", quote))
    split = []
    for t in tokens:  # numbers and negation words are anchors; a segment is cut only around its negation words
        if t.isdigit():
            split.append(t)
            continue
        run = []
        for w in t.split():
            if w in NEGATIONS:
                if run:
                    split.append(" ".join(run))
                split.append(w)
                run = []
            else:
                run.append(w)
        if run:
            split.append(" ".join(run))
    tokens = split
    is_anchor = [t.isdigit() or t in NEGATIONS for t in tokens]
    for k, tok in enumerate(tokens):
        if not is_anchor[k]:
            continue
        before = [tokens[j] for j in range(k - 1, -1, -1) if not is_anchor[j]]
        after = [tokens[j] for j in range(k + 1, len(tokens)) if not is_anchor[j]]
        near = [_skeleton(t) for t in before if len(_skeleton(t)) >= MIN_SEGMENT][:1]
        near += [_skeleton(t) for t in after if len(_skeleton(t)) >= MIN_SEGMENT][:1]
        if not near:
            return False
        if not any(_number_near(tok, seg, page, where, raw) for seg in near):
            return False
    return True


def _number_near(number: str, segment: str, page: str, where: list[int], raw: str) -> bool:
    """True when the number (or negation word) appears within NUMBER_WINDOW characters of the segment."""
    if number.isdigit():
        pattern = re.compile(r"(?<!\d)" + number + r"(?!\d)")
    else:
        pattern = re.compile(r"(?<![\u0621-\u064A])" + number + r"(?![\u0621-\u064A])")
    start = page.find(segment)
    while start != -1:
        lo = max(where[start] - NUMBER_WINDOW, 0)
        hi = where[start + len(segment) - 1] + NUMBER_WINDOW
        if pattern.search(raw, lo, hi + 1):
            return True
        start = page.find(segment, start + 1)
    return False


def find_quote(quote: str, pages: list[tuple[int, str]], claimed_page: int | None) -> int | None:
    """Return the page number that contains the quote, checking the claimed page first.

    The whole quote must be on one page. A quote that joins two passages of the same page is accepted only when
    every passage is found on that page and each is long enough to prove something (15 characters or more).
    An Arabic quote that is not found that way gets one more, letter-level check (_arabic_match)."""
    needle = normalize(quote)
    if len(needle) < 15:  # too short to prove anything
        return None
    ordered = sorted(pages, key=lambda p: p[0] != claimed_page)
    for number, text in ordered:
        if needle in normalize(text):
            return number
    parts = _parts(quote)
    if len(parts) > 1 and all(len(p) >= 15 for p in parts):
        for number, text in ordered:
            page = normalize(text)
            if all(p in page for p in parts):
                return number
    if ARABIC.search(quote):  # Arabic only: English quotes never reach this fallback
        for number, text in ordered:
            if _arabic_match(quote, text):
                return number
    return None


def estimate_cost(model: str, input_tokens: int, cached_tokens: int, output_tokens: int) -> float:
    price_in, price_cached, price_out = PRICES.get(model, (0.0, 0.0, 0.0))
    fresh = max(input_tokens - cached_tokens, 0)
    return (fresh * price_in + cached_tokens * price_cached + output_tokens * price_out) / 1_000_000


def derive_status(verdicts: list[str]) -> str:
    """Overall status from the element verdicts (not_applicable elements already removed)."""
    if not verdicts:
        return "Met"                      # every element is outside this company's case
    if "violated" in verdicts:
        return "Not Met"
    if all(v == "covered" for v in verdicts):
        return "Met"
    if any(v in ("covered", "partly") for v in verdicts):
        return "Partially Met"
    if "missing" in verdicts:
        return "Not Met"
    return INSUFFICIENT


def _clean_id(value: str) -> str:
    """'Article 59(3)' or ' 59 (3) ' -> '59(3)', so a reformatted id still matches its element."""
    return re.sub(r"\s+", "", re.sub(r"^\s*(art(icle)?\.?)\s*", "", value, flags=re.I))


def _call_claude(client, model, effort, instructions, message, schema):
    """Same instructions, message and JSON schema as the OpenAI call, through the Anthropic Messages API."""
    with client.messages.stream(
        model=model, max_tokens=CLAUDE_MAX_TOKENS,
        system=[{"type": "text", "text": instructions, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": message}],
        output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
    ) as stream:
        response = stream.get_final_message()
    if response.stop_reason != "end_turn":
        raise RuntimeError(f"Claude stopped with {response.stop_reason!r} before a complete answer")
    text = next(b.text for b in response.content if b.type == "text")
    u = response.usage
    cached = u.cache_read_input_tokens or 0
    total_in = u.input_tokens + cached + (u.cache_creation_input_tokens or 0)
    return json.loads(text), total_in, cached, u.output_tokens


def _call(client, model, effort, instructions, message, name, schema):
    if is_claude(model):
        return _call_claude(client, model, effort, instructions, message, schema)
    # store=False: OpenAI keeps no copy of the request or answer as application state (company documents are
    # confidential; nothing in Adrej reads a stored response back). Abuse-monitoring logs (up to 30 days) still apply.
    response = client.responses.create(
        model=model, instructions=instructions, input=message, reasoning={"effort": effort}, store=False,
        text={"format": {"type": "json_schema", "name": name, "schema": schema, "strict": True}},
    )
    usage = response.usage
    cached = getattr(getattr(usage, "input_tokens_details", None), "cached_tokens", 0) or 0
    return json.loads(response.output_text), usage.input_tokens, cached, usage.output_tokens


def evaluate_requirement(
    client: OpenAI,
    checklist_id: str,
    title: str,
    elements: list[Element],
    document_type: str,
    pages: list[tuple[int, str]],
    model: str = DEFAULT_MODEL,
    reasoning_effort: str = DEFAULT_EFFORT,
    guidance: str = "",
) -> ItemResult:
    judged = [e for e in elements if e.role == "element"]
    by_id = {e.id: e for e in judged}
    tokens = [0, 0, 0]

    data, i, c, o = _call(client, model, reasoning_effort, SYSTEM_PROMPT,
                          build_user_message(title, elements, document_type, pages, guidance),
                          "element_assessment", OUTPUT_SCHEMA)
    tokens = [tokens[0] + i, tokens[1] + c, tokens[2] + o]
    answered = {}
    for a in data["elements"]:
        a_id = _clean_id(a["id"])
        if a_id in by_id and a_id not in answered:
            answered[a_id] = a
    notes = []
    topic_document = data.get("topic_document", True)
    if not topic_document:
        notes.append(f"Pages are not the company's document on this topic ({data.get('document_title', '')!r}); "
                     "'missing' is read as 'not shown'.")
    if len(answered) < len(judged):
        notes.append(f"Model skipped {len(judged) - len(answered)} element(s); counted as not shown.")

    results: list[ElementResult] = []
    for e in judged:
        a = answered.get(e.id, {"verdict": "not_shown", "page": None, "quote": "", "note": "Not answered."})
        r = ElementResult(e.id, e.text, a["verdict"], a["verdict"], a["page"], a["quote"], False, a["note"])
        if r.verdict in NEEDS_QUOTE:
            found = find_quote(r.quote, pages, r.page)
            if found is None:
                r.verdict, r.changed_by = "not_shown", "quote check"
            else:
                r.quote_verified, r.page = True, found
        elif r.verdict == "not_applicable":
            allowed = e.scope_terms if checklist_id.startswith("POL-") else (e.scope_terms or e.conditional)
            if not allowed:
                r.verdict, r.changed_by = "not_shown", "scope check"
        elif r.verdict == "missing" and not topic_document:
            # silence in a document about something else proves nothing about the company
            r.verdict, r.changed_by = "not_shown", "topic check"
        results.append(r)
    model_status = derive_status([r.model_verdict for r in results if r.model_verdict != "not_applicable"])

    # Re-check every element that would become a gap.
    to_recheck = [r for r in results if r.verdict in RECHECK]
    if to_recheck:
        data, i, c, o = _call(client, model, reasoning_effort, RECHECK_PROMPT,
                              build_recheck_message([by_id[r.id] for r in to_recheck], pages,
                                                    {r.id: r.note for r in to_recheck}),
                              "element_recheck", RECHECK_SCHEMA)
        tokens = [tokens[0] + i, tokens[1] + c, tokens[2] + o]
        found = {_clean_id(a["id"]): a for a in data["elements"] if a["found"]}
        flipped = 0
        for r in to_recheck:
            a = found.get(r.id)
            if a is None:
                continue
            page = find_quote(a["quote"], pages, a["page"])
            if page is not None:
                r.verdict, r.changed_by = "covered", "re-check"
                r.page, r.quote, r.quote_verified = page, a["quote"], True
                r.note = f"Re-check found it: {a['note']}"
                flipped += 1
        notes.append(f"Re-check: {len(to_recheck)} element(s) searched again, {len(found)} reported found, "
                     f"{flipped} accepted with a verified quote.")

    status = derive_status([r.verdict for r in results if r.verdict != "not_applicable"])
    first = next((r for r in results if r.quote_verified), None)
    gaps = [r for r in results if r.verdict in ("partly", "violated", "missing", "not_shown")]
    label = {"partly": "partly met", "violated": "not met", "missing": "not in the document",
             "not_shown": "not shown in the pages"}
    gap_text = "\n".join(f"Article {r.id} ({label[r.verdict]}): {r.note} Regulation: \"{r.text}\"" for r in gaps)
    recommendation = ("Amend or complete the documents so that they meet: "
                      + ", ".join(f"Article {r.id}" for r in gaps) + ".") if gaps and status != INSUFFICIENT else (
        "Provide the documents that show this requirement." if status == INSUFFICIENT else "")
    counts = {v: sum(r.verdict == v for r in results) for v in ("covered", "partly", "violated", "missing",
                                                                 "not_shown", "not_applicable")}
    reasoning = (f"{len(results)} element(s): " + ", ".join(f"{n} {v}" for v, n in counts.items() if n) + ".")
    return ItemResult(
        status=status, model_status=model_status,
        evidence_page=first.page if first else None, evidence_quote=first.quote if first else "",
        quote_verified=first is not None, downgraded=any(r.changed_by == "quote check" for r in results),
        reasoning=reasoning, gap=gap_text if status != "Met" else "", recommendation=recommendation,
        model=model, elements=results, input_tokens=tokens[0], cached_tokens=tokens[1], output_tokens=tokens[2],
        cost_usd=estimate_cost(model, *tokens), notes=notes,
    )
