"""Performance test of the Adrej backend (CPIT499 report, Testing chapter).

Starts the real FastAPI app on a local HTTP port with a temporary database and upload folder (adrej.db and
backend/uploads/ are never touched), then plays one company's journey through the API and times every request:

  1. Sign-up and sign-in (password hashing + one-time code).
  2. Saving the profile and reading the pages the frontend opens (profile, documents, assessments...).
  3. Uploading the company's data room, one request per document type (each upload extracts the PDF text).
  4. Uploading one large generated document of 10, 100 and 300 pages (how extraction time grows with size),
     and one 45 MB file, just under the 50 MB upload limit.
  5. Running a readiness assessment: the time to answer POST /assessments, then the time until it completes.

AI modes:
  --ai off   (default, free) The OpenAI call is switched off, as in the unit tests, so MODEL items stay
             "Pending AI Review". Measures everything the backend does except the LLM.
  --ai live  Calls the real OpenAI API (OPENAI_API_KEY in backend/.env). Each MODEL item is evaluated with one
             call plus the re-check and the Arabic notes (v11.2). Records the time of every item and the tokens
             and cost of every OpenAI request.

The pass thresholds are fixed in THRESHOLDS below, BEFORE any run (the project's rule for every test).

Usage (from backend/):
  python -m scripts.performance_test                       # free run, Rimaal data room, 30 repeats
  python -m scripts.performance_test --ai live             # one real assessment (costs money)
  python -m scripts.performance_test --company holdout5 --repeat 50

Results: printed as a table and saved to backend/results/performance/ (a CSV of every sample and a Markdown
summary for the report).
"""

import argparse
import csv
import os
import statistics
import sys
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

# Before anything from `app`: the shared set-up sets the console email backend and the OTP key.
from scripts import test_server  # noqa: I001
from scripts.test_server import (
    CountingClient,
    OtpInbox,
    load_company,
    page_count,
    profile_answers,
    start_server,
    stop_server,
    temporary_database,
)

import httpx2 as httpx  # noqa: E402  (the project pins httpx2; same API)
import pymupdf  # noqa: E402

from app.services import ai_evaluation  # noqa: E402

RESULTS_DIR = test_server.RESULTS_DIR / "performance"

# Pass thresholds in milliseconds, decided before the first run. The 1 s and 10 s limits are the classic
# response-time limits (Nielsen, Usability Engineering, 1993): about 1 s keeps the user's flow of thought,
# about 10 s is the limit for keeping attention without a progress indicator. Uploads and the assessment
# show a progress indicator in the frontend, so they get longer limits.
THRESHOLDS_MS = {
    "read": 500,                # p95 of every page read (GET)
    "profile_save": 500,        # p95 of PUT /profile
    "sign_in": 1_000,           # p95 of login and of verify-otp (password hashing is slow on purpose)
    "start_assessment": 1_000,  # POST /assessments must answer at once; the work runs in the background
    "upload_request": 10_000,   # every data-room upload request (all files of one document type)
    "upload_300_pages": 60_000, # one 300-page document
    "upload_near_limit": 30_000, # one 45 MB file: transfer, size check and extraction
    "assessment_ai_off": 5_000, # assessment without the LLM: rule engine, database and scoring
    "assessment_live": 15 * 60_000,  # full assessment with the LLM
}
LIVE_COST_LIMIT_USD = 2.00

PORT = 8765  # not 8000/5173: those are the developers' own servers
LARGE_DOC_PAGES = (10, 100, 300)
NEAR_LIMIT_MB = 45  # just under the 50 MB upload limit (storage.MAX_UPLOAD_MB)


# ---------------------------------------------------------------- measurements


@dataclass
class Metric:
    name: str
    group: str            # which threshold applies
    samples_ms: list[float] = field(default_factory=list)
    note: str = ""

    @property
    def stats(self) -> dict[str, float]:
        s = sorted(self.samples_ms)
        # p95 by the nearest-rank method: with 30 samples it is the 29th smallest.
        p95 = s[max(0, -(-95 * len(s) // 100) - 1)]
        return {"n": len(s), "mean": statistics.fmean(s), "median": statistics.median(s), "p95": p95, "max": s[-1]}

    def passed(self) -> bool:
        limit = THRESHOLDS_MS[self.group]
        # Repeated measurements are judged on p95; a single measurement on its value.
        return (self.stats["p95"] if len(self.samples_ms) > 1 else self.samples_ms[0]) <= limit


class Recorder:
    def __init__(self) -> None:
        self.metrics: dict[str, Metric] = {}

    def add(self, name: str, group: str, ms: float, note: str = "") -> None:
        metric = self.metrics.setdefault(name, Metric(name, group))
        metric.samples_ms.append(ms)
        if note:
            metric.note = note


def timed(recorder: Recorder, name: str, group: str, send, expect: int, note: str = "") -> httpx.Response:
    start = time.perf_counter()
    response = send()
    ms = (time.perf_counter() - start) * 1000
    if response.status_code != expect:
        sys.exit(f"{name}: expected HTTP {expect}, got {response.status_code}: {response.text[:300]}")
    recorder.add(name, group, ms, note)
    return response


# ---------------------------------------------------------------- data


def make_large_pdf(pages: int) -> bytes:
    """A text PDF with about 2,500 characters per page, like a dense financial-statements page."""
    line = "Revenue for the year increased due to higher volumes in the cold chain segment and new contracts. "
    doc = pymupdf.open()
    for number in range(1, pages + 1):
        page = doc.new_page()
        page.insert_textbox(pymupdf.Rect(50, 50, 545, 800), f"Page {number}\n" + line * 25, fontsize=8)
    return doc.tobytes()


def make_heavy_pdf(megabytes: int) -> bytes:
    """A 20-page text PDF padded to `megabytes` with random (incompressible) embedded data, like a document
    full of scanned exhibits. Tests transferring and size-checking a file near the upload limit."""
    doc = pymupdf.open(stream=make_large_pdf(20), filetype="pdf")
    doc.embfile_add("exhibits.bin", os.urandom(megabytes * 1024 * 1024))
    return doc.tobytes()


def require_policy(client: httpx.Client) -> None:
    """Accept the policy for this account (test_server.accept_policy), or stop: without it nothing can be saved."""
    response = test_server.accept_policy(client)
    if response.status_code != 200 or not response.json()["user"]["policy_accepted"]:
        sys.exit(f"Accepting the policy failed: HTTP {response.status_code} {response.text}")


# ---------------------------------------------------------------- the journey


def run(args: argparse.Namespace) -> tuple[Recorder, dict]:
    rec = Recorder()
    info: dict = {}
    company, files = load_company(args.company)

    with tempfile.TemporaryDirectory(prefix="adrej-perf-") as tmp:
        tmp = Path(tmp)
        factory = temporary_database(tmp)
        (tmp / "uploads").mkdir()
        inbox = OtpInbox().attach()
        server = start_server(factory, tmp / "uploads", args.port)
        client = httpx.Client(base_url=f"http://127.0.0.1:{args.port}", timeout=None)

        try:
            # 1. Sign-up once, then sign in `repeat` times.
            email = "perf@example.com"
            password = "Perf-test-1234"
            challenge = timed(rec, "POST /auth/register", "sign_in", lambda: client.post(
                "/auth/register", json={"email": email, "password": password, "company_name": company["name"]}), 201)
            session = timed(rec, "POST /auth/verify-otp", "sign_in", lambda: client.post(
                "/auth/verify-otp", json={"challenge_id": challenge.json()["challenge_id"], "code": inbox.codes[-1]}),
                200)
            for _ in range(args.repeat):
                challenge = timed(rec, "POST /auth/login", "sign_in", lambda: client.post(
                    "/auth/login", json={"email": email, "password": password}), 200)
                session = timed(rec, "POST /auth/verify-otp", "sign_in", lambda: client.post(
                    "/auth/verify-otp", json={"challenge_id": challenge.json()["challenge_id"],
                                              "code": inbox.codes[-1]}), 200)
            client.headers["Authorization"] = f"Bearer {session.json()['token']}"
            company_id = session.json()["company"]["id"]
            require_policy(client)  # not timed: a one-time step, before the first PUT /profile

            # 2. Profile and the pages the frontend reads.
            answers = profile_answers(company, args.company)
            for _ in range(args.repeat):
                timed(rec, "PUT /profile", "profile_save", lambda: client.put("/profile", json=answers), 200)
            reads = ["/health", "/auth/me", "/profile", "/document-types", f"/companies/{company_id}/documents"]
            for path in reads:
                for _ in range(args.repeat):
                    timed(rec, f"GET {path}", "read", lambda: client.get(path), 200)

            # 3. The data room: one request per document type, as the upload page sends it.
            by_type: dict[str, list[Path]] = {}
            for doc_type, path in files:
                by_type.setdefault(doc_type, []).append(path)
            total_pages = total_bytes = 0
            for doc_type, paths in by_type.items():
                blobs = [(p.name, p.read_bytes()) for p in paths]
                pages = sum(page_count(b) for _, b in blobs)
                size = sum(len(b) for _, b in blobs)
                total_pages += pages
                total_bytes += size
                timed(rec, f"Upload {doc_type}", "upload_request", lambda: client.post(
                    f"/companies/{company_id}/documents", data={"document_type": doc_type},
                    files=[("file", (n, b, "application/pdf")) for n, b in blobs]), 201,
                    note=f"{len(blobs)} file(s), {pages} pages, {size / 1024:.0f} KB")
            info["data_room"] = f"{len(files)} files, {total_pages} pages, {total_bytes / 1024 / 1024:.2f} MB"

            # 4. Large documents, on a second account so they do not change the assessment below.
            other = httpx.Client(base_url=client.base_url, timeout=None)
            ch = other.post("/auth/register", json={"email": "large@example.com", "password": password,
                                                    "company_name": "Large Docs Co"})
            sess = other.post("/auth/verify-otp", json={"challenge_id": ch.json()["challenge_id"],
                                                        "code": inbox.codes[-1]})
            other.headers["Authorization"] = f"Bearer {sess.json()['token']}"
            other_id = sess.json()["company"]["id"]
            require_policy(other)
            for pages in LARGE_DOC_PAGES:
                blob = make_large_pdf(pages)
                group = "upload_300_pages" if pages == 300 else "upload_request"
                timed(rec, f"Upload one {pages}-page document", group, lambda: other.post(
                    f"/companies/{other_id}/documents", data={"document_type": "financial_statements"},
                    files=[("file", (f"large_{pages}.pdf", blob, "application/pdf"))]), 201,
                    note=f"{len(blob) / 1024 / 1024:.2f} MB")
            blob = make_heavy_pdf(NEAR_LIMIT_MB)
            timed(rec, f"Upload one {NEAR_LIMIT_MB} MB document", "upload_near_limit", lambda: other.post(
                f"/companies/{other_id}/documents", data={"document_type": "financial_statements"},
                files=[("file", ("near_limit.pdf", blob, "application/pdf"))]), 201,
                note=f"{len(blob) / 1024 / 1024:.1f} MB, 20 pages")
            other.close()

            # 5. The assessment.
            calls: list[dict] = []     # one row per MODEL item: time from start to finished result
            api_calls: list[dict] = []  # every OpenAI request: evaluation, re-check, Arabic notes
            if args.ai == "off":
                ai_evaluation.openai_client = lambda: None  # as in the unit tests: MODEL items stay pending
            else:
                real_client = ai_evaluation.openai_client()
                if real_client is None:
                    sys.exit("--ai live needs OPENAI_API_KEY in backend/.env")
                ai_evaluation.openai_client = lambda: CountingClient(real_client, api_calls)
                real_evaluate_one = ai_evaluation.evaluate_one

                def recording(client_, requirement, pages):  # the whole item, Arabic output included
                    start = time.perf_counter()
                    result = real_evaluate_one(client_, requirement, pages)
                    calls.append({"item": requirement.checklist_id, "seconds": time.perf_counter() - start,
                                  "status": result.status})
                    return result

                ai_evaluation.evaluate_one = recording

            created = timed(rec, "POST /assessments (answer)", "start_assessment",
                            lambda: client.post("/assessments"), 202)
            assessment_id = created.json()["id"]
            start = time.perf_counter()
            poll = 0.02 if args.ai == "off" else 2
            while True:
                body = client.get(f"/assessments/{assessment_id}").json()
                if body["status"] != "in_progress":
                    break
                time.sleep(poll)
            group = "assessment_ai_off" if args.ai == "off" else "assessment_live"
            # Measured from the moment POST answered, so the 202 time is not counted twice.
            rec.add("Assessment until completed", group, (time.perf_counter() - start) * 1000,
                    note=f"status {body['status']}, polled every {poll} s")
            if body["status"] != "completed":
                sys.exit(f"The assessment ended as {body['status']}.")
            statuses: dict[str, int] = {}
            for result in body["results"]:
                statuses[result["status"]] = statuses.get(result["status"], 0) + 1
            info["assessment"] = {"score": body.get("overall_score"), "level": body.get("readiness_level"),
                                  "items": len(body["results"]), "statuses": statuses}

            for path in ["/assessments", f"/assessments/{assessment_id}"]:
                for _ in range(args.repeat):
                    timed(rec, f"GET {path}", "read", lambda: client.get(path), 200)

            if calls:
                info["ai_items"] = sorted(calls, key=lambda c: -c["seconds"])
                info["api_calls"] = api_calls
                info["ai_cost_usd"] = sum(c["cost_usd"] for c in api_calls)
        finally:
            client.close()
            stop_server(server, factory)
    return rec, info


# ---------------------------------------------------------------- report


def write_results(rec: Recorder, info: dict, args: argparse.Namespace) -> tuple[Path, Path]:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    raw = RESULTS_DIR / f"perf_{args.company}_ai-{args.ai}_{stamp}.csv"
    with raw.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["test", "sample", "ms"])
        for metric in rec.metrics.values():
            for i, ms in enumerate(metric.samples_ms, 1):
                writer.writerow([metric.name, i, f"{ms:.2f}"])

    lines = [
        f"# Performance test - {args.company}, AI {args.ai}",
        "",
        f"Run: {datetime.now():%Y-%m-%d %H:%M}, Python {sys.version.split()[0]}, {os.cpu_count()} CPU cores, "
        f"repeat {args.repeat}. Data room: {info.get('data_room')}.",
        "",
        "| ID | Test | n | Mean (ms) | Median (ms) | p95 (ms) | Max (ms) | Limit (ms) | Result | Note |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for i, m in enumerate(rec.metrics.values(), 1):
        s = m.stats
        lines.append(
            f"| PT-{i:02d} | {m.name} | {s['n']} | {s['mean']:.1f} | {s['median']:.1f} | {s['p95']:.1f} | "
            f"{s['max']:.1f} | {THRESHOLDS_MS[m.group]:,} | {'Pass' if m.passed() else 'Fail'} | {m.note} |"
        )
    lines += ["", f"Assessment: {info.get('assessment')}"]
    if "ai_cost_usd" in info:
        items = info["ai_items"]
        secs = [c["seconds"] for c in items]
        api = info["api_calls"]
        lines += [
            f"AI items: {len(items)}, per item mean {statistics.fmean(secs):.1f} s, median "
            f"{statistics.median(secs):.1f} s, max {max(secs):.1f} s; OpenAI requests {len(api)} "
            f"(input {sum(c['input_tokens'] for c in api):,} tokens of which cached "
            f"{sum(c['cached_tokens'] for c in api):,}, output {sum(c['output_tokens'] for c in api):,}); "
            f"total cost USD {info['ai_cost_usd']:.3f} (limit {LIVE_COST_LIMIT_USD:.2f}): "
            f"{'Pass' if info['ai_cost_usd'] <= LIVE_COST_LIMIT_USD else 'Fail'}.",
            "",
            "| Item | Seconds | Status |",
            "|---|---|---|",
            *(f"| {c['item']} | {c['seconds']:.1f} | {c['status']} |" for c in items),
        ]
    summary = RESULTS_DIR / f"perf_{args.company}_ai-{args.ai}_{stamp}.md"
    summary.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return raw, summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--company", default="holdout3", help="Folder in data/tests with index.json (default Rimaal)")
    parser.add_argument("--ai", choices=["off", "live"], default="off")
    parser.add_argument("--repeat", type=int, default=30, help="Repeats of every quick request (default 30)")
    parser.add_argument("--port", type=int, default=PORT)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.ai == "live":
        print("Live mode: real OpenAI calls for one company; the cost is measured and printed at the end.")
    rec, info = run(args)
    raw, summary = write_results(rec, info, args)
    print(summary.read_text(encoding="utf-8"))
    print(f"Saved: {raw}\n       {summary}")
    failed = [m.name for m in rec.metrics.values() if not m.passed()]
    if args.ai == "live" and info.get("ai_cost_usd", 0) > LIVE_COST_LIMIT_USD:
        failed.append("AI cost")
    print("RESULT:", "PASS" if not failed else f"FAIL ({', '.join(failed)})")


if __name__ == "__main__":
    main()
