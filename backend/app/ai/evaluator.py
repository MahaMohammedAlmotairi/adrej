"""Evaluate one checklist requirement against a set of document pages with an LLM.

The model's answer is only trusted when its evidence quote is found, word for
word, in one of the pages it was given. Otherwise the result is downgraded to
"Insufficient Evidence". This is the guard against invented evidence.
"""

import json
import re
import unicodedata
from dataclasses import dataclass, field

from openai import OpenAI

from app.ai.prompts import OUTPUT_SCHEMA, PROMPT_VERSION, SYSTEM_PROMPT, build_user_message

DEFAULT_MODEL = "gpt-6-luna"

# USD per 1M tokens: (input, cached input, output). Standard tier, short context.
# Source: OpenAI API pricing page, October 2026. Update if prices change.
PRICES = {
    "gpt-6-luna": (0.10, 0.01, 0.50),
    "gpt-6.1-sol": (2.00, 0.10, 10.00),
    "gpt-6-astra": (10.00, 1.00, 50.00),
}

STATUSES_NEEDING_QUOTE = {"Met", "Partially Met", "Not Met"}
INSUFFICIENT = "Insufficient Evidence"


@dataclass
class ItemResult:
    status: str                  # final status after the quote check
    model_status: str            # what the model answered before the check
    evidence_page: int | None
    evidence_quote: str
    quote_verified: bool
    downgraded: bool             # True when the quote check overruled the model
    reasoning: str
    gap: str
    recommendation: str
    model: str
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


def find_quote(quote: str, pages: list[tuple[int, str]], claimed_page: int | None) -> int | None:
    """Return the page number that contains the quote, checking the claimed page first."""
    needle = normalize(quote)
    if len(needle) < 15:  # too short to prove anything
        return None
    ordered = sorted(pages, key=lambda p: p[0] != claimed_page)
    for number, text in ordered:
        if needle in normalize(text):
            return number
    return None


def estimate_cost(model: str, input_tokens: int, cached_tokens: int, output_tokens: int) -> float:
    price_in, price_cached, price_out = PRICES.get(model, (0.0, 0.0, 0.0))
    fresh = max(input_tokens - cached_tokens, 0)
    return (fresh * price_in + cached_tokens * price_cached + output_tokens * price_out) / 1_000_000


def evaluate_requirement(
    client: OpenAI,
    requirement: str,
    document_type: str,
    pages: list[tuple[int, str]],
    model: str = DEFAULT_MODEL,
    reasoning_effort: str = "low",
    guidance: str = "",
) -> ItemResult:
    """Ask the model to judge one requirement, then verify its evidence quote."""
    response = client.responses.create(
        model=model,
        instructions=SYSTEM_PROMPT,
        input=build_user_message(requirement, document_type, pages, guidance),
        reasoning={"effort": reasoning_effort},
        text={"format": {"type": "json_schema", "name": "requirement_assessment",
                         "schema": OUTPUT_SCHEMA, "strict": True}},
    )
    data = json.loads(response.output_text)

    usage = response.usage
    cached = getattr(getattr(usage, "input_tokens_details", None), "cached_tokens", 0) or 0
    result = ItemResult(
        status=data["status"],
        model_status=data["status"],
        evidence_page=data["evidence_page"],
        evidence_quote=data["evidence_quote"],
        quote_verified=False,
        downgraded=False,
        reasoning=data["reasoning"],
        gap=data["gap"],
        recommendation=data["recommendation"],
        model=model,
        input_tokens=usage.input_tokens,
        cached_tokens=cached,
        output_tokens=usage.output_tokens,
        cost_usd=estimate_cost(model, usage.input_tokens, cached, usage.output_tokens),
    )

    if result.model_status in STATUSES_NEEDING_QUOTE:
        found_on = find_quote(result.evidence_quote, pages, result.evidence_page)
        if found_on is None:
            result.status = INSUFFICIENT
            result.downgraded = True
            result.notes.append("Quote not found in the provided pages; downgraded.")
        else:
            result.quote_verified = True
            if found_on != result.evidence_page:
                result.notes.append(f"Page corrected from {result.evidence_page} to {found_on}.")
                result.evidence_page = found_on
    return result
