"""Evaluate one requirement several times and keep the majority status (decided 2026-11-09, Maha).

The test sets are scored on the majority answer of 3 runs, so the backend runs the same way: the system the
company gets is the system that was measured. In the hold-outs, a single run once marked an element covered
that the other two runs (and the answer key) marked partly; the majority removed that missed gap.

Use evaluate_requirement_majority() in the backend for every MODEL row, in place of evaluate_requirement().
"""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

from app.ai.evaluator import ItemResult, evaluate_requirement
from app.ai.prompts import STATUSES

RUNS = 3
# Later in STATUSES = more cautious: Met < Partially Met < Not Met < Insufficient Evidence.
CAUTION = {status: rank for rank, status in enumerate(STATUSES)}


def majority_status(statuses: list[str]) -> str:
    """Most common status; a tie (for example three different answers) goes to the more cautious status."""
    counts = Counter(statuses)
    return max(counts, key=lambda s: (counts[s], CAUTION.get(s, 0)))


def evaluate_requirement_majority(client, *args, runs: int = RUNS, **kwargs) -> ItemResult:
    """Run evaluate_requirement `runs` times in parallel and return the majority result.

    Takes exactly the arguments of evaluate_requirement. The returned ItemResult is the first run whose status
    is the majority status, so its evidence, gap and recommendation agree with that status. Tokens and cost are
    the totals of all runs, and a note records every run's status.
    """
    with ThreadPoolExecutor(max_workers=runs) as pool:
        results = list(pool.map(lambda _: evaluate_requirement(client, *args, **kwargs), range(runs)))
    statuses = [r.status for r in results]
    status = majority_status(statuses)
    chosen = next(r for r in results if r.status == status)
    return replace(
        chosen,
        input_tokens=sum(r.input_tokens for r in results),
        cached_tokens=sum(r.cached_tokens for r in results),
        output_tokens=sum(r.output_tokens for r in results),
        cost_usd=sum(r.cost_usd for r in results),
        notes=chosen.notes + [f"Majority of {runs} runs: {', '.join(statuses)} -> {status}"],
    )
