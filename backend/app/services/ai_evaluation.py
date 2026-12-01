"""Run the AI evaluator (app/ai) on the MODEL requirements of an assessment.

Each requirement is judged against every page of the company's uploaded documents of the
requirement's evidence type (app/ai/README.md, "Page selection": the simplest option until
page search exists). One requirement takes several seconds, so they are evaluated in
parallel. The worker threads never touch the database: the pages are read before and the
results are saved after.

After the English evaluation (the measured system), each item gets its Arabic texts from
app.ai.arabic.arabic_result (app/ai/README.md, "Arabic output"): one more call per item with
gaps, to translate the notes. It never changes the English result and never raises.
"""

import logging
import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from dotenv import load_dotenv
from openai import (
    OpenAI,
    OpenAIError,
    APIConnectionError,
    APITimeoutError,
    RateLimitError,
    AuthenticationError,
    BadRequestError,
    APIStatusError,
)

from app.ai.arabic import arabic_result
from app.ai.elements import split_elements
from app.ai.evaluator import evaluate_requirement, find_quote
from app.ai.guidance import guidance_for
from app.models import Document, Requirement
from app.services.document_types import name_ar
from app.services.rule_engine import INSUFFICIENT, RuleResult, label
from app.settings import ENV_PATH

logger = logging.getLogger(__name__)

# Shown, and not scored, while a MODEL requirement has no AI result.
PENDING_AI = "Pending AI Review"

# Requirements evaluated at the same time.
WORKERS = 8


@dataclass
class Page:
    document: str  # the uploaded file's original name
    number: int    # the real page number in that file
    text: str


@dataclass
class AIResult(RuleResult):
    # One dict per regulation element, ready to be saved as an AssessmentElement row.
    elements: list[dict] = field(default_factory=list)
    prompt_version: str | None = None
    arabic_version: str | None = None


def _pending_result(
    requirement: Requirement,
    exc: Exception,
    operation: str,
) -> AIResult:
    """Return a pending result when an AI operation fails."""
    logger.exception(
        "%s failed for requirement %s.",
        operation,
        requirement.checklist_id,
    )
    return AIResult(
        PENDING_AI,
        evidence=f"{operation} failed ({type(exc).__name__}).",
    )


def openai_client() -> OpenAI | None:
    """The OpenAI client, or None when OPENAI_API_KEY is not configured."""
    load_dotenv(ENV_PATH)

    if not os.getenv("OPENAI_API_KEY"):
        return None

    return OpenAI()


def pages_by_type(documents: list[Document]) -> dict[str, list[Page]]:
    """Every page with text, grouped by document type."""
    grouped: dict[str, list[Page]] = {}

    for document in documents:
        for page in document.pages:
            if page.text.strip():
                grouped.setdefault(document.document_type, []).append(
                    Page(document.original_name, page.page_number, page.text)
                )

    return grouped


def document_of(quote: str, page: int | None, pages: list[Page]) -> str | None:
    """The file whose page holds the quote. Two files of one type can both have a page 3."""
    if not quote or page is None:
        return None

    for name in dict.fromkeys(p.document for p in pages):
        own = [(p.number, p.text) for p in pages if p.document == name]

        if find_quote(quote, own, page) == page:
            return name

    return None


def evaluate_one(
    client: OpenAI,
    requirement: Requirement,
    pages: list[Page],
) -> AIResult:
    """Evaluate one MODEL requirement. Never raises: a failure leaves it pending."""

    doc_type = requirement.evidence_document

    if not pages:
        return AIResult(
            INSUFFICIENT,
            gap=f'No "{label(doc_type)}" document with readable text was uploaded.',
            recommendation=f'Upload the company\'s "{label(doc_type)}" document as a text PDF.',
            gap_ar=f"لم يُرفع مستند «{name_ar(doc_type)}» بنص قابل للقراءة.",
            recommendation_ar=f"يُرجى رفع مستند «{name_ar(doc_type)}» الخاص بالشركة بصيغة PDF نصية.",
        )

    elements = split_elements(requirement.checklist_id, requirement.regulation_text)

    if not any(e.role == "element" for e in elements):
        # With nothing to judge the evaluator would answer Met, so never send it.
        logger.error(
            "%s has no regulation text to evaluate.",
            requirement.checklist_id,
        )
        return AIResult(PENDING_AI, evidence="No regulation text to evaluate.")

    # English AI evaluation
    try:
        result = evaluate_requirement(
            client,
            checklist_id=requirement.checklist_id,
            title=requirement.condition_text,
            elements=elements,
            document_type=doc_type,
            pages=[(p.number, p.text) for p in pages],
            guidance=guidance_for(requirement.checklist_id),
        )

    except AuthenticationError as exc:
        return _pending_result(requirement, exc, "OpenAI authentication")

    except RateLimitError as exc:
        return _pending_result(requirement, exc, "OpenAI rate limit")

    except APITimeoutError as exc:
        return _pending_result(requirement, exc, "OpenAI request timeout")

    except APIConnectionError as exc:
        return _pending_result(requirement, exc, "OpenAI connection")

    except BadRequestError as exc:
        return _pending_result(requirement, exc, "OpenAI invalid request")

    except APIStatusError as exc:
        return _pending_result(requirement, exc, "OpenAI API status")

    except OpenAIError as exc:
        return _pending_result(requirement, exc, "OpenAI API")

    except Exception as exc:
        return _pending_result(requirement, exc, "AI evaluation")

    # Arabic translation is separate from English evaluation.
    # A translation failure must not invalidate the English result.
    try:
        arabic = arabic_result(client, requirement.checklist_id, result) or {}

    except Exception:
        logger.exception(
            "Arabic translation failed for requirement %s.",
            requirement.checklist_id,
        )
        arabic = {}

    notes_ar = arabic.get("notes_ar") or {}

    # Locate the source document for the evidence.
    evidence = None

    if result.evidence_page is not None:
        document = document_of(result.evidence_quote, result.evidence_page, pages)
        evidence = f'{document}, page {result.evidence_page}: "{result.evidence_quote}"'

    # Build the final result without changing the English evaluation.
    return AIResult(
        result.status,
        evidence=evidence,
        gap=result.gap or None,
        recommendation=result.recommendation or None,
        prompt_version=result.prompt_version,
        gap_ar=arabic.get("gap_ar"),
        recommendation_ar=arabic.get("recommendation_ar"),
        arabic_version=arabic.get("arabic_version"),
        elements=[
            {
                "element_id": e.id,
                "text": e.text,
                "verdict": e.verdict,
                "model_verdict": e.model_verdict,
                "document": document_of(e.quote, e.page, pages) if e.quote_verified else None,
                "page": e.page,
                "quote": e.quote or None,
                "quote_verified": e.quote_verified,
                "note": e.note or None,
                "note_ar": notes_ar.get(e.id),
                "changed_by": e.changed_by or None,
            }
            for e in result.elements
        ],
    )


def evaluate_model_requirements(
    requirements: list[Requirement],
    documents: list[Document],
) -> dict[str, AIResult]:
    """checklist_id -> result for every MODEL requirement. Pending when there is no API key."""

    if not requirements:
        return {}

    # Handle failures while creating the OpenAI client.
    try:
        client = openai_client()

    except OpenAIError as exc:
        logger.exception("Could not initialize the OpenAI client.")
        return {
            r.checklist_id: AIResult(
                PENDING_AI,
                evidence=f"OpenAI client initialization failed ({type(exc).__name__}).",
            )
            for r in requirements
        }

    except Exception as exc:
        logger.exception("Unexpected error initializing the OpenAI client.")
        return {
            r.checklist_id: AIResult(
                PENDING_AI,
                evidence=f"AI client initialization failed ({type(exc).__name__}).",
            )
            for r in requirements
        }

    if client is None:
        logger.warning(
            "OPENAI_API_KEY is not set; MODEL requirements stay %r.",
            PENDING_AI,
        )
        return {r.checklist_id: AIResult(PENDING_AI) for r in requirements}

    pages = pages_by_type(documents)

    # Worker threads evaluate requirements independently.
    # Database operations remain outside the worker threads.
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        results = pool.map(
            lambda r: evaluate_one(
                client,
                r,
                pages.get(r.evidence_document, []),
            ),
            requirements,
        )

        return {
            r.checklist_id: result
            for r, result in zip(requirements, results)
        }