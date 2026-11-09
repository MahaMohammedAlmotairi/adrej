"""Run the AI evaluator (app/ai) on the MODEL requirements of an assessment.

Each requirement is judged against every page of the company's uploaded documents of the
requirement's evidence type (app/ai/README.md, "Page selection": the simplest option until
page search exists). One requirement takes several seconds, so they are evaluated in
parallel. The worker threads never touch the database: the pages are read before and the
results are saved after.
"""

import logging
import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from dotenv import load_dotenv
from openai import OpenAI

from app.ai.elements import split_elements
from app.ai.evaluator import find_quote
from app.ai.guidance import guidance_for
from app.ai.majority import evaluate_requirement_majority
from app.models import Document, Requirement
from app.services.rule_engine import INSUFFICIENT, RuleResult, label
from app.settings import ENV_PATH

logger = logging.getLogger(__name__)

# Shown, and not scored, while a MODEL requirement has no AI result: no API key, or the call failed.
PENDING_AI = "Pending AI Review"

# Requirements evaluated at the same time (the same default as scripts/evaluate_test_set.py).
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


def openai_client() -> OpenAI | None:
    """The OpenAI client, or None when OPENAI_API_KEY is not set in the environment or backend/.env."""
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


def evaluate_one(client: OpenAI, requirement: Requirement, pages: list[Page]) -> AIResult:
    """Evaluate one MODEL requirement. Never raises: a failure leaves it pending."""
    doc_type = requirement.evidence_document
    if not pages:
        return AIResult(
            INSUFFICIENT,
            gap=f'No "{label(doc_type)}" document with readable text was uploaded.',
            recommendation=f'Upload the company\'s "{label(doc_type)}" document as a text PDF.',
        )

    elements = split_elements(requirement.checklist_id, requirement.regulation_text)
    if not any(e.role == "element" for e in elements):
        # With nothing to judge the evaluator would answer Met, so never send it.
        logger.error("%s has no regulation text to evaluate.", requirement.checklist_id)
        return AIResult(PENDING_AI, evidence="No regulation text to evaluate.")

    try:
        result = evaluate_requirement_majority(  # 3 runs, majority status (app/ai/majority.py)
            client,
            checklist_id=requirement.checklist_id,
            title=requirement.condition_text,
            elements=elements,
            document_type=doc_type,
            pages=[(p.number, p.text) for p in pages],
            guidance=guidance_for(requirement.checklist_id),  # the text the hold-out tests were run with
        )
    except Exception as exc:  # network error, quota, invalid answer...
        logger.exception("AI evaluation of %s failed.", requirement.checklist_id)
        return AIResult(PENDING_AI, evidence=f"AI evaluation failed ({type(exc).__name__}).")

    evidence = None
    if result.evidence_page is not None:
        document = document_of(result.evidence_quote, result.evidence_page, pages)
        evidence = f'{document}, page {result.evidence_page}: "{result.evidence_quote}"'
    return AIResult(
        result.status,
        evidence=evidence,
        gap=result.gap or None,
        recommendation=result.recommendation or None,
        prompt_version=result.prompt_version,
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
                "changed_by": e.changed_by or None,
            }
            for e in result.elements
        ],
    )


def evaluate_model_requirements(requirements: list[Requirement], documents: list[Document]) -> dict[str, AIResult]:
    """checklist_id -> result for every MODEL requirement. Pending for all when there is no API key."""
    if not requirements:
        return {}
    client = openai_client()
    if client is None:
        logger.warning("OPENAI_API_KEY is not set; MODEL requirements stay %r.", PENDING_AI)
        return {r.checklist_id: AIResult(PENDING_AI) for r in requirements}

    pages = pages_by_type(documents)
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        results = pool.map(lambda r: evaluate_one(client, r, pages.get(r.evidence_document, [])), requirements)
        return {r.checklist_id: result for r, result in zip(requirements, results)}
