"""System test of the Adrej backend (CPIT499 report, Testing chapter: system testing).

Black-box, end-to-end: the real FastAPI app runs on a local HTTP port with a temporary database and upload folder
(scripts/test_server.py; adrej.db and backend/uploads/ are never touched). Every scenario is played as a user
would, through HTTP only, and every result is read back from the API. Nothing inside the app is called to check
a result. The expected values come from the specification (CLAUDE.md "Decisions (scoring & evaluation)", the
checklist rows served by GET /requirements, and the answer key of Rimaal, data/tests/holdout3_test_set.json),
computed in this file independently of the app's own scoring code.

Scenarios and the requirements they verify (Cpit498_Final_Report_Group5.pdf, sections 3.1 and 3.2; the report
numbers them without IDs, so FR1-FR7 and NFR1-NFR4 follow its order):
  ST-01a Ready company (Rimaal), market value and public float entered   FR1-FR7
  ST-01b Same company, market value and public float left empty          FR1, FR5, FR6
  ST-02  Critical item: no financial statements uploaded                 FR4, FR5, FR6
  ST-03  Missing documents: no governance or filing documents            FR2, FR4, FR5, FR6
  ST-04  Two companies: B cannot read or change A's data                 NFR3
  ST-05  Second assessment of one company                                FR3, FR7 (and the FR2 observation)
  ST-06  Password reset in the middle of the journey                     NFR3 (sign-in has no FR in the report)
  ST-07  Evaluation requested with an incomplete profile                 FR1, FR3
  ST-08  Data entry before accepting the privacy policy                  NFR3 (consent: no FR in the report)
  Not covered here: NFR1 (scripts/performance_test.py), NFR2 usability (needs the UI or user testing),
  NFR4 accuracy (hold-outs with scripts/evaluate_test_set.py; --ai live adds an end-to-end check).

AI modes:
  --ai key   (default, free, deterministic) The model step is replaced by a stub at evaluate_requirement: it
             returns the answer key's status of each MODEL item, with element verdicts taken from the key that
             give that same status. Everything else is the real app: the rule engine, the "no document of this
             type -> Insufficient Evidence" path (evaluate_one), arabic_result, document_of, scoring, the summary
             and the database. openai_client() returns a dummy client that refuses every call, so no request can
             reach OpenAI; the Arabic note translation it refuses falls back to English, as the app is designed to.
  --ai live  ST-01a only, with the real OpenAI API (OPENAI_API_KEY in backend/.env, about USD 0.25). Compares
             every MODEL item with the answer key. Rimaal is development/selection data (the model comparison
             and v11.2 were decided on the six test sets), so this is an end-to-end check on development data,
             NOT the accuracy number for the report (that comes from the real company's hold-out).

PASS CRITERIA (written 2026-11-19 BEFORE the first run; see PASS_CRITERIA below for the exact text per scenario).
ST-08 was added 2026-11-19 with the consent check, its criterion written before its first run.
Every account accepts the terms of use and privacy policy right after signing up (Harness.sign_up, through
test_server.accept_policy), as the consent modal does; ST-08 alone signs up without accepting.
A scenario passes only if every one of its checks passes; the run passes only if every scenario passes.
A failed check is reported as it is: never change the app or the expected value to make a test pass.

Usage (from backend/):
  python -m scripts.system_test               # all scenarios, answer-key stub (free)
  python -m scripts.system_test --ai live     # ST-01a with the real model (costs money)

Results: printed and saved to backend/results/system/system_<mode>_<timestamp>.md (the table for the report).
"""

import argparse
import itertools
import json
import re
import sys
import tempfile
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from pathlib import Path

# Before anything from `app`: the shared set-up sets the console email backend and the OTP key.
from scripts import test_server  # noqa: I001
from scripts.test_server import (
    TESTS_DIR,
    CountingClient,
    OtpInbox,
    load_company,
    page_count,
    start_server,
    stop_server,
    temporary_database,
)

import httpx2 as httpx  # noqa: E402  (the project pins httpx2; same API)

from app.ai import evaluator  # noqa: E402  (only the result types the stub must hand back)
from app.services import ai_evaluation  # noqa: E402

RESULTS_DIR = test_server.RESULTS_DIR / "system"
COMPANY = "holdout3"  # Rimaal Packaging Industries Company
KEY_FILE = TESTS_DIR / "holdout3_test_set.json"
PORT = 8766  # not 8000/5173 (the developers' servers) nor 8765 (performance_test)
PASSWORD = "System-test-1234"
NEW_PASSWORD = "System-test-5678"

# ---------------------------------------------------------------- the specification (CLAUDE.md), not app code

STATUS_POINTS = {"Met": 1.0, "Partially Met": 0.5, "Not Met": 0.0, "Insufficient Evidence": 0.0}
GROUP_WEIGHTS = {"ELIGIBILITY": 35, "DOCS_GOVERNANCE": 25, "POST_LISTING": 20, "SUBMISSION": 20}
HIGH, MEDIUM = 80, 50
CRITICAL_ITEMS = {"CHK-047", "CHK-048", "CHK-052"}
CAPPING = {"Not Met", "Insufficient Evidence"}
STATUS_AR = {
    "Met": "مستوفى",
    "Partially Met": "مستوفى جزئياً",
    "Not Met": "غير مستوفى",
    "Insufficient Evidence": "لا توجد أدلة كافية",
    "Not Applicable": "لا ينطبق",
}
LEVEL_AR = {"High": "مرتفع", "Medium": "متوسط", "Low": "منخفض"}
CHECK_UPLOAD_AR = "تأكد من رفع المستند الصحيح"  # the summary's advice when a critical item has no evidence
ARABIC = re.compile(r"[؀-ۿ]")

# Live mode: the hold-out pass rule of CLAUDE.md, applied to this end-to-end run.
LIVE_MIN_ACCURACY = 0.85
LIVE_COST_LIMIT_USD = 2.00

ASSESSMENT_TIMEOUT_S = {"key": 30, "live": 15 * 60}
STUB_GATE_TIMEOUT_S = 30

PASS_CRITERIA = {
    "all": "Every HTTP status code is the expected one; every assessment ends 'completed' (not 'failed') within "
           "30 s (key) or 15 min (live).",
    "ST-01a": "A session only after the OTP; profile_complete true; 13 uploads 201. Exactly the 34 non-INFO rows, "
              "each with a status (none Pending); every status equals the oracle (MODEL = key, CHK-205/206/207 and "
              "CHK-090 (DOC, no government approvals) Not Applicable, the other 5 DOC rows Met, LR-01/02 Met at exactly 300,000,000 and 30%); no MODEL row "
              "contradicts its own elements; groups 81 / 73 / 83 / 88 (exact 81.25 / 73.33 / 83.33 / 87.5), overall 81 "
              "(exact 80.94), High, not capped; summary gives the score and the level in Arabic and no cap; next_steps = "
              "the WITH_ADVISORS rows of GET /requirements and none of them scored; documents = the 13 files with "
              "their page counts; every row has an Arabic title_ar and status_ar, and an Arabic gap_ar / "
              "recommendation_ar wherever it has an English gap / recommendation.",
    "ST-01b": "LR-01/02 Insufficient Evidence with an 'Enter the ... in the company profile' recommendation; "
              "ELIGIBILITY 56 (exact 56.25); overall 72 (exact 72.19); Medium; all ST-01a report checks.",
    "ST-02": "CHK-047/048/049/050/052 Insufficient Evidence with a recommendation starting 'Upload'; critical items "
             "exactly {CHK-047, CHK-048, CHK-052}; level Low although the overall (66, exact 65.63) is >= 50; "
             "the summary names the three items and says to check the right document was uploaded.",
    "ST-03": "CHK-106, CG-05..CG-10 (MODEL) and CHK-099 (DOC) Insufficient Evidence (none Not Met), recommendation "
             "starting 'Upload' and an Arabic one; DOCS_GOVERNANCE 37 (exact 36.67), SUBMISSION 63 (exact 62.5), "
             "overall 67 (exact 66.77), Medium.",
    "ST-04": "With B's token: A's company, documents, document pages, upload, delete and assessment all 404 (also A's "
             "document ids under B's own company); B's history does not contain A's assessment; without a token "
             "401; afterwards A still has the same documents, profile and assessment.",
    "ST-05": "Second POST while the first runs: 409 assessment_in_progress with the first one's id. History lists "
             "both, newest first; assessment 1 keeps its 13 documents, assessment 2 lists 12 (one deleted in "
             "between); assessment 1's results unchanged. FR2 observation: after completion every document and its "
             "pages can still be read.",
    "ST-06": "After the reset: every old token 401 on /auth/me; the old password cannot sign in; the new one can "
             "(with OTP); the new session sees the same profile, documents and assessments.",
    "ST-07": "POST /assessments with an empty and with a partly answered profile: 409 company_incomplete with "
             "missing_fields = the unanswered fields; no assessment created; market 'Nomu' rejected with 422.",
    "ST-08": "A signed-in account that has not accepted the policy: GET /auth/me shows policy_accepted false, no "
             "policy_accepted_at and a current_policy_version; upload, PUT /profile and POST /assessments each 403 "
             "policy_not_accepted naming that version; nothing saved (no documents, no assessment, profile still "
             "incomplete). After POST /auth/accept-policy with that version: 200, policy_accepted true with a time; "
             "(added 2026-11-28, before its run) sent with language 'en', policy_accepted_language is 'en'; "
             "the same upload 201 and listed.",
    "live": "ST-01a's checks with the expected score computed from the statuses the system returned; missed gaps "
            "(key Not Met / Partially Met, system Met) = 0; status agreement with the key >= 85%; cost printed "
            "(limit USD 2.00). End-to-end check on development data, not the report's accuracy number.",
}

REPORT_VS_CODE = [
    "FR5 says the LLM extracts the readiness score, gaps and recommendations. In the system the LLM gives one verdict "
    "per regulation element; code derives each item's status from them, computes the score (app/services/scoring.py) "
    "and writes the summary (app/services/report.py). The tests check the implemented behaviour.",
    "FR2 says the files are used temporarily during the analysis. The backend keeps every document after the analysis "
    "until the user deletes it (checked in ST-05); the frontend replaces the documents when a new analysis starts "
    "(analysis-app/src/services/analyses.ts deletes, then uploads).",
    "FR1 scope: the market accepts only 'Main' (ST-07). The legal form accepts LLC and JSC, so 'LLC only' is a "
    "scoping decision, not a rule the API enforces.",
    "Sign-up, sign-in with a one-time code and password reset (ST-06) have no FR in the report.",
]


def derive_status(verdicts: list[str]) -> str:
    """Item status from element verdicts, the strict rule of CLAUDE.md (decided 2026-11-07), written here again."""
    verdicts = [v for v in verdicts if v != "not_applicable"]
    if not verdicts:
        return "Met"
    if "violated" in verdicts:
        return "Not Met"
    if all(v == "covered" for v in verdicts):
        return "Met"
    if any(v in ("covered", "partly") for v in verdicts):
        return "Partially Met"
    if "missing" in verdicts:
        return "Not Met"
    return "Insufficient Evidence"


def expected_status(row: dict, profile: dict, uploaded_types: set[str], model_status: dict[str, str]) -> str:
    """What the specification says a scored row must come out as for this company."""
    if row["applies_if"] and not profile.get(row["applies_if"]):
        return "Not Applicable"
    if row["evaluated_by"] == "CODE":
        value = profile.get(row["profile_field"])
        if value is None:
            return "Insufficient Evidence"
        return "Met" if value >= row["expected_value"] else "Not Met"
    if row["evidence_document"] not in uploaded_types:  # DOC and MODEL: no document, no evidence
        return "Insufficient Evidence"
    if row["evaluated_by"] == "DOC":
        return "Met"
    return model_status[row["checklist_id"]]


def half_up(value: Fraction) -> int:
    """The specification's rounding: to a whole number, halves up (82.5 -> 83), never Python's round()."""
    return int((Decimal(value.numerator) / Decimal(value.denominator)).quantize(Decimal(1), rounding=ROUND_HALF_UP))


@dataclass
class Expected:
    groups: dict[str, int | None]  # whole numbers, each rounded once from its exact value
    exact_groups: dict[str, Fraction | None]
    scoreable: dict[str, int]
    overall: int  # rounded once from the exact weighted sum of the exact group scores
    exact_overall: Fraction
    level: str  # from the rounded overall
    capped: bool
    critical: set[str]


def expected_score(rows: dict[str, dict], statuses: dict[str, str]) -> Expected:
    exact, scoreable = {}, {}
    for group in GROUP_WEIGHTS:
        scored = [s for cid, s in statuses.items() if rows[cid]["score_group"] == group and s in STATUS_POINTS]
        scoreable[group] = len(scored)
        exact[group] = Fraction(sum(STATUS_POINTS[s] for s in scored)) / len(scored) * 100 if scored else None
    counted = {g: v for g, v in exact.items() if v is not None}
    exact_overall = sum(v * GROUP_WEIGHTS[g] for g, v in counted.items()) / sum(GROUP_WEIGHTS[g] for g in counted)
    overall = half_up(exact_overall)
    groups = {g: None if v is None else half_up(v) for g, v in exact.items()}
    critical = {cid for cid in CRITICAL_ITEMS if statuses.get(cid) in CAPPING}
    level = "Low" if critical else ("High" if overall >= HIGH else "Medium" if overall >= MEDIUM else "Low")
    return Expected(groups, exact, scoreable, overall, exact_overall, level, bool(critical), critical)


# ---------------------------------------------------------------- the model stub (--ai key)


def load_key() -> dict[str, dict]:
    cases = json.loads(KEY_FILE.read_text(encoding="utf-8"))["cases"]
    return {c["checklist_id"]: c for c in cases}


def consistent_verdicts(case: dict, element_ids: list[str]) -> dict[str, str] | None:
    """Element verdicts accepted by the key that give exactly the key's status: the first accepted verdict of each
    element when that works, otherwise the first combination of accepted verdicts that does. None if impossible."""
    accepted = case["expected_elements"]
    ids = [i for i in element_ids if i in accepted]
    first = {i: accepted[i][0] for i in ids}
    if derive_status(list(first.values())) == case["expected_status"]:
        return first
    options = [accepted[i] for i in ids]
    if eval_size(options) > 200_000:
        return None
    for combo in itertools.product(*options):
        if derive_status(list(combo)) == case["expected_status"]:
            return dict(zip(ids, combo))
    return None


def eval_size(options: list[list[str]]) -> int:
    size = 1
    for o in options:
        size *= len(o)
    return size


class DummyClient:
    """Stands in for the OpenAI client in --ai key mode. Refuses every call, so nothing can reach OpenAI."""

    def __init__(self) -> None:
        self.refused = 0
        self.responses = self

    def create(self, **kwargs):
        self.refused += 1
        raise RuntimeError("system test --ai key: no OpenAI call is allowed")


class KeyStub:
    """Replaces app.services.ai_evaluation.evaluate_requirement: the answer key instead of the model.

    `gate` lets a scenario hold every evaluation until it says so (ST-05 needs an assessment in progress).
    """

    def __init__(self, key: dict[str, dict]) -> None:
        self.key = key
        self.gate = threading.Event()
        self.gate.set()
        self.calls = 0
        self.first_verdicts_used = 0

    def __call__(self, client, checklist_id, title, elements, document_type, pages, guidance="", **kwargs):
        if not self.gate.wait(STUB_GATE_TIMEOUT_S):
            raise TimeoutError("the system test never released the stub's gate")
        self.calls += 1
        case = self.key[checklist_id]
        judged = [e for e in elements if e.role == "element"]
        verdicts = consistent_verdicts(case, [e.id for e in judged])
        if verdicts is None:
            raise ValueError(f"{checklist_id}: no accepted element verdicts give the key status")
        results = []
        for e in judged:
            verdict = verdicts.get(e.id, "not_applicable")
            note = "" if verdict == "covered" else f"Answer key verdict: {verdict} (system test stub)."
            results.append(evaluator.ElementResult(
                id=e.id, text=e.text, model_verdict=verdict, verdict=verdict, page=None, quote="",
                quote_verified=False, note=note,
            ))
        gaps = [r for r in results if r.verdict in ("partly", "missing", "violated", "not_shown")]
        status = case["expected_status"]
        return evaluator.ItemResult(
            status=status, model_status=status, evidence_page=None, evidence_quote="", quote_verified=False,
            downgraded=False, reasoning="answer-key stub",
            gap="\n".join(f"{r.id} ({r.verdict}): {r.note}" for r in gaps) if status != "Met" else "",
            recommendation=("Revise or complete the documents to meet: " + ", ".join(r.id for r in gaps))
            if status != "Met" and gaps else "",
            model="answer-key stub", elements=results,
        )


def stub_preflight(key: dict[str, dict]) -> list[str]:
    """Before any run: every key case must have element verdicts that give its own status (else listed)."""
    from app.ai.elements import split_elements  # harness check of the stub's input, not of a result
    from scripts.import_checklist import load_rows

    rows = {r["checklist_id"]: r for r in load_rows()}
    lines = []
    for cid, case in key.items():
        ids = [e.id for e in split_elements(cid, rows[cid]["regulation_text"]) if e.role == "element"]
        verdicts = consistent_verdicts(case, ids)
        first = {i: case["expected_elements"][i][0] for i in ids if i in case["expected_elements"]}
        if verdicts is None:
            lines.append(f"{cid}: IMPOSSIBLE (no accepted verdicts give {case['expected_status']})")
        elif verdicts != first:
            lines.append(f"{cid}: uses accepted second readings to give {case['expected_status']}")
    return lines


# ---------------------------------------------------------------- recording checks


class Abort(Exception):
    """A step failed in a way that makes the rest of the scenario meaningless."""


@dataclass
class Check:
    what: str
    expected: str
    actual: str
    ok: bool


@dataclass
class Scenario:
    sid: str
    title: str
    frs: str
    steps: str
    expected: str
    checks: list[Check] = field(default_factory=list)
    error: str | None = None
    seconds: float = 0.0

    def check(self, what: str, expected, actual, ok: bool | None = None) -> bool:
        ok = (expected == actual) if ok is None else ok
        self.checks.append(Check(what, short(expected), short(actual), bool(ok)))
        return bool(ok)

    def whole(self, what: str, expected: int, exact: Fraction, actual) -> bool:
        """The app must send exactly the whole number (JSON 81 or 81.0), rounded half up from the exact value."""
        ok = isinstance(actual, (int, float)) and actual == expected
        return self.check(what, f"{expected} (exact {float(exact):.2f})", actual, ok)

    def http(self, what: str, response: httpx.Response, code: int, abort: bool = True) -> httpx.Response:
        ok = self.check(f"{what}: HTTP", code, response.status_code)
        if not ok:
            self.checks[-1].actual = short(f"{response.status_code} {response.text}")
            if abort:
                raise Abort(f"{what}: expected HTTP {code}, got {response.status_code}")
        return response

    @property
    def passed(self) -> bool:
        return self.error is None and bool(self.checks) and all(c.ok for c in self.checks)


def short(value, limit: int = 160) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
    text = text.replace("\n", " ").replace("|", "/")
    return text if len(text) <= limit else text[: limit - 3] + "..."


# ---------------------------------------------------------------- talking to the app


@dataclass
class Account:
    email: str
    client: httpx.Client
    company_id: int
    token: str


class Harness:
    def __init__(self, base_url: str, inbox: OtpInbox, mode: str) -> None:
        self.base_url = base_url
        self.inbox = inbox
        self.mode = mode
        self.anon = httpx.Client(base_url=base_url, timeout=60)
        self.company, self.files = load_company(COMPANY)
        self.rows = {r["checklist_id"]: r for r in self.anon.get("/requirements").json()}
        self.scored = {cid for cid, r in self.rows.items() if r["evaluated_by"] != "INFO"}
        self.with_advisors = {cid for cid, r in self.rows.items() if r["required_at"] == "WITH_ADVISORS"}
        self.key = load_key()
        self.key_status = {cid: c["expected_status"] for cid, c in self.key.items()}
        self.clients: list[httpx.Client] = [self.anon]

    def close(self) -> None:
        for client in self.clients:
            client.close()

    def new_client(self, token: str | None = None) -> httpx.Client:
        client = httpx.Client(base_url=self.base_url, timeout=60)
        if token:
            client.headers["Authorization"] = f"Bearer {token}"
        self.clients.append(client)
        return client

    def sign_up(self, s: Scenario, email: str, company_name: str | None = None, accept_policy: bool = True) -> Account:
        """Register and verify the code. Then accept the policy, as the consent modal makes every user do before
        anything else (accept_policy=False only for ST-08)."""
        name = company_name or self.company["name"]
        reg = s.http("register", self.anon.post(
            "/auth/register", json={"email": email, "password": PASSWORD, "company_name": name}), 201)
        s.check("register gives no session before the code", False, "token" in reg.json())
        session = s.http("verify-otp", self.anon.post(
            "/auth/verify-otp", json={"challenge_id": reg.json()["challenge_id"], "code": self.inbox.codes[-1]}), 200)
        body = session.json()
        account = Account(email, self.new_client(body["token"]), body["company"]["id"], body["token"])
        if accept_policy:
            accepted = s.http("accept policy", test_server.accept_policy(account.client), 200).json()
            s.check("policy accepted", True, accepted["user"]["policy_accepted"])
        return account

    def sign_in(self, s: Scenario, email: str, password: str, expect: int = 200) -> str | None:
        login = s.http(f"login {email}", self.anon.post(
            "/auth/login", json={"email": email, "password": password}), expect, abort=expect == 200)
        if expect != 200:
            return None
        session = s.http("verify-otp after login", self.anon.post(
            "/auth/verify-otp", json={"challenge_id": login.json()["challenge_id"], "code": self.inbox.codes[-1]}),
            200)
        return session.json()["token"]

    def profile(self, with_values: bool = True) -> dict:
        answers = test_server.profile_answers(self.company, COMPANY)
        if with_values:  # exactly at the thresholds: >= means Met (boundary value)
            answers["expected_market_value"] = 300_000_000
            answers["public_ownership_percentage"] = 30
        return answers

    def set_profile(self, s: Scenario, account: Account, answers: dict) -> None:
        body = s.http("PUT /profile", account.client.put("/profile", json=answers), 200).json()
        s.check("profile complete after saving", True, body["profile_complete"])
        for name, value in answers.items():
            if body.get(name) != value:
                s.check(f"profile echoes {name}", value, body.get(name))

    def upload(self, s: Scenario, account: Account, skip_types: set[str] = frozenset()) -> list[tuple[str, str, int]]:
        """The data room, one request per document type as the upload page sends it. Returns what was uploaded."""
        by_type: dict[str, list[Path]] = {}
        for doc_type, path in self.files:
            if doc_type not in skip_types:
                by_type.setdefault(doc_type, []).append(path)
        uploaded = []
        for doc_type, paths in by_type.items():
            blobs = [(p.name, p.read_bytes()) for p in paths]
            s.http(f"upload {doc_type}", account.client.post(
                f"/companies/{account.company_id}/documents", data={"document_type": doc_type},
                files=[("file", (n, b, "application/pdf")) for n, b in blobs]), 201)
            uploaded += [(doc_type, n, page_count(b)) for n, b in blobs]
        listed = s.http("GET documents", account.client.get(f"/companies/{account.company_id}/documents"), 200)
        s.check("documents listed after upload", len(uploaded), len(listed.json()))
        return uploaded

    def start(self, s: Scenario, account: Account) -> int:
        created = s.http("POST /assessments", account.client.post("/assessments"), 202).json()
        s.check("new assessment answers in_progress", "in_progress", created["status"])
        return created["id"]

    def wait(self, s: Scenario, account: Account, assessment_id: int) -> dict:
        deadline = time.time() + ASSESSMENT_TIMEOUT_S[self.mode]
        poll = 0.05 if self.mode == "key" else 3
        while True:  # polling is not counted as checks (their number depends on timing), only a failed poll is
            response = account.client.get(f"/assessments/{assessment_id}")
            if response.status_code != 200:
                s.http("GET assessment while polling", response, 200)
            body = response.json()
            if body["status"] != "in_progress" or time.time() > deadline:
                break
            time.sleep(poll)
        if not s.check("assessment completed", "completed", body["status"]):
            raise Abort(f"assessment ended as {body['status']}")
        return body

    def assess(self, s: Scenario, account: Account) -> dict:
        return self.wait(s, account, self.start(s, account))

    # ------------------------------------------------------------ the report checks shared by ST-01..03

    def check_report(self, s: Scenario, body: dict, profile: dict, uploaded: list[tuple[str, str, int]]) -> dict:
        results = {r["checklist_id"]: r for r in body["results"]}
        s.check("results = the scored (non-INFO) rows", sorted(self.scored), sorted(results))
        pending = sorted(cid for cid, r in results.items() if r["status"] not in STATUS_AR)
        s.check("every scored row has a status (none pending)", [], pending)

        types = {t for t, _, _ in uploaded}
        model = self.key_status if self.mode == "key" else {cid: r["status"] for cid, r in results.items()}
        want = {cid: expected_status(self.rows[cid], profile, types, model) for cid in self.scored}
        wrong = {cid: f"{want[cid]} -> {results.get(cid, {}).get('status')}" for cid in want
                 if results.get(cid, {}).get("status") != want[cid]}
        s.check(f"every status equals the oracle ({len(want) - len(wrong)}/{len(want)})", {}, wrong)

        contradictions = {
            cid: r["status"] for cid, r in results.items()
            if r["elements"] and derive_status([e["verdict"] for e in r["elements"]]) != r["status"]
        }
        s.check("no MODEL row contradicts its own element verdicts", {}, contradictions)

        exp = expected_score(self.rows, {cid: r["status"] for cid, r in results.items()} if self.mode == "live"
                             else want)
        groups = {g["group"]: g for g in body["groups"]}
        for group, value in exp.groups.items():
            g = groups.get(group, {})
            if value is None:
                s.check(f"{group} not scored", None, g.get("score"))
            else:
                s.whole(f"{group} score", value, exp.exact_groups[group], g.get("score"))
                s.check(f"{group} scoreable items", exp.scoreable[group], g.get("scoreable"))
            s.check(f"{group} weight", GROUP_WEIGHTS[group], g.get("weight"))
        s.whole("overall score", exp.overall, exp.exact_overall, body["overall_score"])
        s.check("readiness level", exp.level, body["readiness_level"])
        s.check("capped by a critical item", exp.capped, body["capped_by_critical_item"])
        s.check("critical items that cap", sorted(exp.critical), sorted(i["checklist_id"] for i in body["critical_items"]))

        summary = body.get("summary") or ""
        s.check("summary written", True, bool(summary.strip()))
        s.check("summary gives the overall score", True, f"{body['overall_score']:g}%" in summary)
        s.check("summary gives the level in Arabic", True, LEVEL_AR[exp.level] in summary)
        if exp.capped:
            s.check("summary names the capping items", sorted(exp.critical),
                    sorted(cid for cid in exp.critical if cid in summary))
        else:
            s.check("summary mentions no cap", False, "محدود" in summary)

        steps = {n["checklist_id"] for n in body["next_steps"]}
        s.check("next_steps = the WITH_ADVISORS rows", sorted(self.with_advisors), sorted(steps))
        s.check("no next step is scored", [], sorted(steps & set(results)))

        docs = sorted((d["document_type"], d["original_name"], d["page_count"]) for d in body["documents"])
        s.check("assessment lists the documents it was run on", sorted(uploaded), docs)

        missing_ar = sorted(
            cid for cid, r in results.items()
            if not ARABIC.search(r.get("title_ar") or "")
            or r.get("status_ar") != STATUS_AR.get(r["status"])
            or (r["gap"] and not ARABIC.search(r.get("gap_ar") or ""))
            or (r["recommendation"] and not ARABIC.search(r.get("recommendation_ar") or ""))
        )
        s.check("Arabic title, status, gap and recommendation on every row", [], missing_ar)
        return results


# ---------------------------------------------------------------- the scenarios


def st01(h: Harness, s: Scenario, with_values: bool) -> None:
    tag = "a" if with_values else "b"
    email = f"rimaal-{tag}@example.com"
    if with_values:
        s.check("protected page without a session", 401, h.anon.get("/profile").status_code)
    account = h.sign_up(s, email)
    profile = h.profile(with_values)
    h.set_profile(s, account, profile)
    uploaded = h.upload(s, account)
    s.check("data room uploaded (files)", 13, len(uploaded))
    body = h.assess(s, account)
    results = h.check_report(s, body, profile, uploaded)
    if not with_values:
        for cid in ("LR-01", "LR-02"):
            s.check(f"{cid} recommendation asks for the profile value", True,
                    (results[cid]["recommendation"] or "").startswith("Enter the"))
    if h.mode == "live":
        live_accuracy(h, s, results)


def live_accuracy(h: Harness, s: Scenario, results: dict) -> None:
    rows = []
    for cid, key in sorted(h.key_status.items()):
        got = results[cid]["status"]
        missed = key in ("Not Met", "Partially Met") and got == "Met"
        rows.append((cid, key, got, got == key, missed))
    matches = sum(r[3] for r in rows)
    missed = [r[0] for r in rows if r[4]]
    s.live_rows = rows  # type: ignore[attr-defined]
    s.check("missed gaps (key Not Met / Partially Met, system Met)", [], missed)
    s.check(f"status agreement with the key >= {LIVE_MIN_ACCURACY:.0%} ({matches}/{len(rows)})", True,
            matches / len(rows) >= LIVE_MIN_ACCURACY)


def st02(h: Harness, s: Scenario) -> None:
    account = h.sign_up(s, "rimaal-nofs@example.com")
    profile = h.profile()
    h.set_profile(s, account, profile)
    uploaded = h.upload(s, account, skip_types={"financial_statements"})
    body = h.assess(s, account)
    results = h.check_report(s, body, profile, uploaded)
    no_fs = ["CHK-047", "CHK-048", "CHK-049", "CHK-050", "CHK-052"]
    s.check("financial-statement items are Insufficient Evidence", {c: "Insufficient Evidence" for c in no_fs},
            {c: results[c]["status"] for c in no_fs})
    s.check("their recommendation asks to upload the document", [],
            [c for c in no_fs if not (results[c]["recommendation"] or "").startswith("Upload")])
    s.check("level is Low", "Low", body["readiness_level"])
    s.check("the percentage alone would not be Low (cap, not score)", True, body["overall_score"] >= MEDIUM)
    s.check("summary says to check the right document was uploaded", True, CHECK_UPLOAD_AR in (body["summary"] or ""))


def st03(h: Harness, s: Scenario) -> None:
    account = h.sign_up(s, "rimaal-nogov@example.com")
    profile = h.profile()
    h.set_profile(s, account, profile)
    uploaded = h.upload(s, account, skip_types={"governance_documents", "filing_documents"})
    body = h.assess(s, account)
    results = h.check_report(s, body, profile, uploaded)
    missing = ["CHK-099", "CHK-106", "CG-05", "CG-06", "CG-07", "CG-08", "CG-09", "CG-10"]
    s.check("items without their document are Insufficient Evidence, not Not Met",
            {c: "Insufficient Evidence" for c in missing}, {c: results[c]["status"] for c in missing})
    s.check("their recommendation asks to upload the document", [],
            [c for c in missing if not (results[c]["recommendation"] or "").startswith("Upload")])
    s.check("their Arabic recommendation asks to upload it", [],
            [c for c in missing if "رفع" not in (results[c]["recommendation_ar"] or "")])


def st04(h: Harness, s: Scenario) -> None:
    a = h.sign_up(s, "company-a@example.com", "Company A")
    h.set_profile(s, a, h.profile())
    blob = next(p for t, p in h.files if t == "commercial_registration").read_bytes()
    up = s.http("A uploads", a.client.post(f"/companies/{a.company_id}/documents",
                data={"document_type": "commercial_registration"},
                files=[("file", ("cr.pdf", blob, "application/pdf"))]), 201).json()
    doc_a = up[0]["id"]
    assessment_a = h.assess(s, a)["id"]
    before_docs = a.client.get(f"/companies/{a.company_id}/documents").json()
    before_profile = a.client.get("/profile").json()

    b = h.sign_up(s, "company-b@example.com", "Company B")
    h.set_profile(s, b, {**h.profile(), "expected_market_value": 1, "public_ownership_percentage": 1})
    A = f"/companies/{a.company_id}"
    attempts = [
        ("B reads A's company", lambda: b.client.get(A)),
        ("B lists A's documents", lambda: b.client.get(f"{A}/documents")),
        ("B reads A's document pages", lambda: b.client.get(f"{A}/documents/{doc_a}/pages")),
        ("B uploads into A's company", lambda: b.client.post(
            f"{A}/documents", data={"document_type": "commercial_registration"},
            files=[("file", ("x.pdf", blob, "application/pdf"))])),
        ("B deletes A's document", lambda: b.client.delete(f"{A}/documents/{doc_a}")),
        ("B reads A's document via B's own company", lambda: b.client.get(
            f"/companies/{b.company_id}/documents/{doc_a}/pages")),
        ("B deletes A's document via B's own company", lambda: b.client.delete(
            f"/companies/{b.company_id}/documents/{doc_a}")),
        ("B reads A's assessment", lambda: b.client.get(f"/assessments/{assessment_a}")),
    ]
    for what, send in attempts:
        s.check(f"{what}: HTTP", 404, send().status_code)
    s.check("B's history does not contain A's assessment", [],
            [x["id"] for x in b.client.get("/assessments").json() if x["id"] == assessment_a])
    s.check("no token: A's documents", 401, h.anon.get(f"{A}/documents").status_code)
    s.check("no token: A's assessment", 401, h.anon.get(f"/assessments/{assessment_a}").status_code)
    s.check("A's documents unchanged", before_docs, a.client.get(f"{A}/documents").json())
    s.check("A's profile unchanged", before_profile, a.client.get("/profile").json())
    s.check("A still reads its assessment", 200, a.client.get(f"/assessments/{assessment_a}").status_code)


def st05(h: Harness, s: Scenario, stub: KeyStub) -> None:
    account = h.sign_up(s, "rimaal-twice@example.com")
    h.set_profile(s, account, h.profile())
    uploaded = h.upload(s, account)
    stub.gate.clear()  # hold the evaluation so the first assessment stays in progress
    try:
        first = h.start(s, account)
        second_try = s.http("second POST while running", account.client.post("/assessments"), 409, abort=False)
        detail = second_try.json().get("detail", {}) if second_try.status_code == 409 else {}
        s.check("refused as assessment_in_progress", "assessment_in_progress", detail.get("code"))
        s.check("refusal names the running assessment", first, detail.get("assessment_id"))
    finally:
        stub.gate.set()
    body1 = h.wait(s, account, first)

    victim = next(d for d in account.client.get(f"/companies/{account.company_id}/documents").json()
                  if d["original_name"] == "03e_working_capital_statement.pdf")
    s.http("delete one document", account.client.delete(
        f"/companies/{account.company_id}/documents/{victim['id']}"), 204)
    second = h.assess(s, account)["id"]

    history = s.http("GET /assessments", account.client.get("/assessments"), 200).json()
    s.check("history lists both, newest first", [second, first], [x["id"] for x in history])
    s.check("history: both completed", ["completed", "completed"], [x["status"] for x in history])
    a1 = account.client.get(f"/assessments/{first}").json()
    a2 = account.client.get(f"/assessments/{second}").json()
    docs = lambda b: sorted((d["document_type"], d["original_name"], d["page_count"]) for d in b["documents"])  # noqa: E731
    s.check("assessment 1 keeps its 13 documents", sorted(uploaded), docs(a1))
    s.check("assessment 2 lists the 12 documents it ran on",
            sorted(u for u in uploaded if u[1] != victim["original_name"]), docs(a2))
    s.check("assessment 1's results unchanged", body1["results"], a1["results"])

    # FR2 observation: what happens to the documents after the analysis.
    listed = account.client.get(f"/companies/{account.company_id}/documents").json()
    s.check("documents still stored after the analysis (FR2: kept until deleted)", 12, len(listed))
    unreadable = [d["original_name"] for d in listed
                  if account.client.get(f"/companies/{account.company_id}/documents/{d['id']}/pages").status_code != 200]
    s.check("every stored document's pages can still be read", [], unreadable)


def st06(h: Harness, s: Scenario) -> None:
    email = "rimaal-reset@example.com"
    account = h.sign_up(s, email)
    h.set_profile(s, account, h.profile())
    h.upload(s, account, skip_types={"financial_statements"})
    h.assess(s, account)
    second_token = h.sign_in(s, email, PASSWORD)  # a second device
    old_tokens = [account.token, second_token]
    before = {
        "profile": account.client.get("/profile").json(),
        "documents": account.client.get(f"/companies/{account.company_id}/documents").json(),
        "assessments": account.client.get("/assessments").json(),
    }

    forgot = s.http("forgot-password", h.anon.post("/auth/forgot-password", json={"email": email}), 200).json()
    reset = s.http("reset-password/verify", h.anon.post("/auth/reset-password/verify", json={
        "challenge_id": forgot["challenge_id"], "code": h.inbox.codes[-1]}), 200).json()
    session = s.http("reset-password", h.anon.post("/auth/reset-password", json={
        "reset_token": reset["reset_token"], "new_password": NEW_PASSWORD}), 200).json()

    for i, token in enumerate(old_tokens, 1):
        s.check(f"old session {i} revoked", 401, h.new_client(token).get("/auth/me").status_code)
    s.check("old password refused", 401, h.anon.post(
        "/auth/login", json={"email": email, "password": PASSWORD}).status_code)
    signed_in = h.sign_in(s, email, NEW_PASSWORD)
    for label, token in (("session from the reset", session["token"]), ("new sign-in", signed_in)):
        client = h.new_client(token)
        s.check(f"{label}: profile unchanged", before["profile"], client.get("/profile").json())
        s.check(f"{label}: documents unchanged", before["documents"],
                client.get(f"/companies/{account.company_id}/documents").json())
        s.check(f"{label}: assessments unchanged", before["assessments"], client.get("/assessments").json())


def st07(h: Harness, s: Scenario) -> None:
    account = h.sign_up(s, "incomplete@example.com", "Incomplete Co")
    all_questions = ["legal_form", "market", "has_employee_share_plan", "has_material_restructuring",
                     "has_government_approvals"]
    for answers, missing in (({}, all_questions), ({"legal_form": "LLC", "market": "Main"}, all_questions[2:])):
        profile = s.http("PUT /profile (partial)", account.client.put("/profile", json=answers), 200).json()
        s.check(f"profile incomplete with {sorted(answers) or 'no answers'}", False, profile["profile_complete"])
        s.check("profile lists the missing fields", missing, profile["missing_fields"])
        refused = s.http("POST /assessments with an incomplete profile", account.client.post("/assessments"), 409,
                         abort=False)
        detail = refused.json().get("detail", {}) if refused.status_code == 409 else {}
        s.check("refused as company_incomplete", "company_incomplete", detail.get("code"))
        s.check("refusal lists the missing fields", missing, detail.get("missing_fields"))
    s.check("no assessment was created", [], account.client.get("/assessments").json())
    s.check("market 'Nomu' is out of scope (422)", 422, account.client.put(
        "/profile", json={**h.profile(), "market": "Nomu"}).status_code)


def st08(h: Harness, s: Scenario) -> None:
    account = h.sign_up(s, "no-consent@example.com", "No Consent Co", accept_policy=False)
    user = s.http("GET /auth/me", account.client.get("/auth/me"), 200).json()["user"]
    version = user["current_policy_version"]
    s.check("not accepted yet", False, user["policy_accepted"])
    s.check("no acceptance time yet", None, user["policy_accepted_at"])
    s.check("a current policy version is given", True, bool(version), bool(version))

    blob = next(p for t, p in h.files if t == "commercial_registration").read_bytes()
    upload = lambda: account.client.post(  # noqa: E731
        f"/companies/{account.company_id}/documents", data={"document_type": "commercial_registration"},
        files=[("file", ("cr.pdf", blob, "application/pdf"))])
    for what, send in (
        ("upload", upload),
        ("PUT /profile", lambda: account.client.put("/profile", json=h.profile())),
        ("POST /assessments", lambda: account.client.post("/assessments")),
    ):
        refused = s.http(f"{what} without consent", send(), 403, abort=False)
        detail = refused.json().get("detail", {}) if refused.status_code == 403 else {}
        s.check(f"{what}: refused as policy_not_accepted", "policy_not_accepted", detail.get("code"))
        s.check(f"{what}: refusal names the current version", version, detail.get("current_policy_version"))
    s.check("no document saved", [], account.client.get(f"/companies/{account.company_id}/documents").json())
    s.check("no assessment created", [], account.client.get("/assessments").json())
    s.check("profile not saved (still incomplete)", False, account.client.get("/profile").json()["profile_complete"])

    accepted = s.http("accept the policy", account.client.post(
        "/auth/accept-policy", json={"policy_version": version, "language": "en"}), 200).json()["user"]
    s.check("accepted", True, accepted["policy_accepted"])
    s.check("acceptance language recorded", "en", accepted["policy_accepted_language"])
    s.check("acceptance time recorded", True, bool(accepted["policy_accepted_at"]), bool(accepted["policy_accepted_at"]))
    s.check("GET /auth/me shows it", True, account.client.get("/auth/me").json()["user"]["policy_accepted"])
    s.http("the same upload after accepting", upload(), 201)
    s.check("the document is listed", ["cr.pdf"],
            [d["original_name"] for d in account.client.get(f"/companies/{account.company_id}/documents").json()])


SCENARIOS = [
    ("ST-01a", "Ready company (Rimaal), market value and public float entered", "FR1-FR7",
     "Register, verify OTP, complete profile (300,000,000 SAR, 30%), upload the 13-file data room, request an "
     "assessment, wait until completed, read the report", lambda h, s, stub: st01(h, s, True)),
    ("ST-01b", "Ready company, market value and public float left empty", "FR1, FR5, FR6",
     "As ST-01a without the two optional profile values", lambda h, s, stub: st01(h, s, False)),
    ("ST-02", "Critical item: no financial statements", "FR4, FR5, FR6",
     "As ST-01a without the financial_statements files", lambda h, s, stub: st02(h, s)),
    ("ST-03", "Missing documents: no governance or filing documents", "FR2, FR4, FR5, FR6",
     "As ST-01a without governance_documents and filing_documents", lambda h, s, stub: st03(h, s)),
    ("ST-04", "Two companies: B cannot reach A's data", "NFR3",
     "A uploads and assesses; B signs up and tries to read, upload and delete A's data", lambda h, s, stub: st04(h, s)),
    ("ST-05", "Second assessment of one company", "FR3, FR7 (FR2 observation)",
     "Start an assessment, request a second while it runs, delete one document, run a second assessment, read the "
     "history and both reports", lambda h, s, stub: st05(h, s, stub)),
    ("ST-06", "Password reset in the middle of the journey", "NFR3 (sign-in: no FR)",
     "Sign up, upload, assess, sign in on a second device, reset the password with the emailed code",
     lambda h, s, stub: st06(h, s)),
    ("ST-07", "Evaluation requested with an incomplete profile", "FR1, FR3",
     "Request an assessment with no answers and with partial answers; save market 'Nomu'",
     lambda h, s, stub: st07(h, s)),
    ("ST-08", "Data entry before accepting the privacy policy", "NFR3 (consent: no FR in the report)",
     "Sign up without accepting the policy; upload, save the profile and request an assessment; accept; upload again",
     lambda h, s, stub: st08(h, s)),
]


# ---------------------------------------------------------------- run and report


def run(args: argparse.Namespace) -> tuple[list[Scenario], dict]:
    info: dict = {}
    key = load_key()
    stub = KeyStub(key)
    api_calls: list[dict] = []
    dummy = DummyClient()
    if args.ai == "key":
        problems = stub_preflight(key)
        info["stub_preflight"] = problems
        if any("IMPOSSIBLE" in p for p in problems):
            sys.exit("The stub cannot give these key statuses consistently:\n" + "\n".join(problems))
        ai_evaluation.openai_client = lambda: dummy
        ai_evaluation.evaluate_requirement = stub
    else:
        real = ai_evaluation.openai_client()
        if real is None:
            sys.exit("--ai live needs OPENAI_API_KEY in backend/.env")
        ai_evaluation.openai_client = lambda: CountingClient(real, api_calls)

    chosen = [sc for sc in SCENARIOS if args.ai == "key" or sc[0] == "ST-01a"]
    if args.only:
        chosen = [sc for sc in chosen if sc[0] in args.only]
    scenarios = []
    with tempfile.TemporaryDirectory(prefix="adrej-system-") as tmp:
        tmp = Path(tmp)
        factory = temporary_database(tmp)
        (tmp / "uploads").mkdir()
        inbox = OtpInbox().attach()
        server = start_server(factory, tmp / "uploads", args.port)
        h = Harness(f"http://127.0.0.1:{args.port}", inbox, args.ai)
        try:
            for sid, title, frs, steps, play in chosen:
                expected = PASS_CRITERIA["live"] if args.ai == "live" else PASS_CRITERIA[sid]
                s = Scenario(sid, title, frs, steps, expected)
                start = time.perf_counter()
                try:
                    play(h, s, stub)
                except Abort as exc:
                    s.error = str(exc)
                except Exception as exc:  # a crash of the test itself is a failure, reported as it is
                    s.error = f"{type(exc).__name__}: {exc}"
                s.seconds = time.perf_counter() - start
                stub.gate.set()
                scenarios.append(s)
                print(f"{sid}: {'PASS' if s.passed else 'FAIL'} ({sum(c.ok for c in s.checks)}/{len(s.checks)} "
                      f"checks, {s.seconds:.1f} s){' - ' + s.error if s.error else ''}")
        finally:
            h.close()
            stop_server(server, factory)
    info["stub_calls"] = stub.calls
    info["dummy_refused"] = dummy.refused
    if api_calls:
        info["api_calls"] = len(api_calls)
        info["cost_usd"] = sum(c["cost_usd"] for c in api_calls)
    return scenarios, info


def write_results(scenarios: list[Scenario], info: dict, args: argparse.Namespace) -> Path:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    lines = [
        f"# System test - AI mode {args.ai}",
        "",
        f"Run: {datetime.now():%Y-%m-%d %H:%M}, Python {sys.version.split()[0]}. Company: Rimaal Packaging "
        f"Industries (data/tests/{COMPANY}, 13 PDFs). Black-box: every step and every check goes through the HTTP "
        "API of the real app (temporary database and upload folder).",
        "",
    ]
    if args.ai == "key":
        lines += [
            "Oracle: MODEL items take the answer-key status (data/tests/holdout3_test_set.json) through a stub at "
            "evaluate_requirement; all other statuses, the group scores, the overall score, the level and the "
            "critical-item cap are computed by hand in the test from the rules in CLAUDE.md (not by the app's "
            "scoring code), each score rounded once to a whole number, halves up, and compared exactly. "
            f"Stub calls: {info['stub_calls']}. Element verdicts: "
            + ("first accepted key verdict of every element gives the key status for all 23 MODEL rows."
               if not info.get("stub_preflight") else "; ".join(info["stub_preflight"]))
            + f" OpenAI calls refused by the dummy client (Arabic note translations, which fall back to English "
            f"by design): {info['dummy_refused']}.",
            "",
        ]
    else:
        lines += [
            "**Live mode: end-to-end check on development data, NOT the accuracy number for the report.** Rimaal "
            "is one of the six sets the model comparison and v11.2 were decided on; the reportable accuracy comes "
            "from the real company's hold-out.",
            "",
        ]
    lines += [
        "| ID | Scenario | FR(s) | Steps | Expected | Actual | Result |",
        "|---|---|---|---|---|---|---|",
    ]
    for s in scenarios:
        failed = [c for c in s.checks if not c.ok]
        if s.passed:
            actual = f"As expected: {len(s.checks)}/{len(s.checks)} checks passed"
        else:
            parts = [f"{c.what}: expected {c.expected}, got {c.actual}" for c in failed[:4]]
            if s.error:
                parts.append(f"stopped: {s.error}")
            actual = f"{len(s.checks) - len(failed)}/{len(s.checks)} checks passed. " + "; ".join(parts)
        lines.append(f"| {s.sid} | {s.title} | {s.frs} | {s.steps} | {s.expected} | {short(actual, 600)} | "
                     f"{'Pass' if s.passed else 'Fail'} |")
    lines += ["", f"All scenarios: {PASS_CRITERIA['all']}", ""]

    for s in scenarios:
        live_rows = getattr(s, "live_rows", None)
        if live_rows:
            matches = sum(r[3] for r in live_rows)
            lines += [
                f"## {s.sid} live: MODEL items against the answer key",
                "",
                f"Matches {matches}/{len(live_rows)} ({matches / len(live_rows):.0%}), mismatches "
                f"{len(live_rows) - matches}, missed gaps {sum(r[4] for r in live_rows)}. OpenAI requests "
                f"{info.get('api_calls', 0)}, cost USD {info.get('cost_usd', 0):.3f} (limit {LIVE_COST_LIMIT_USD:.2f}).",
                "",
                "| Item | Key | System | Match | Missed gap |",
                "|---|---|---|---|---|",
                *(f"| {r[0]} | {r[1]} | {r[2]} | {'yes' if r[3] else 'no'} | {'YES' if r[4] else ''} |"
                  for r in live_rows),
                "",
            ]

    lines += ["## Differences between the report (CPIT498) and the system", ""]
    lines += [f"- {d}" for d in REPORT_VS_CODE]
    lines += ["", "## Every check", ""]
    for s in scenarios:
        lines += [f"### {s.sid} {s.title} ({'Pass' if s.passed else 'Fail'}, {s.seconds:.1f} s)", "",
                  "| Check | Expected | Actual | Result |", "|---|---|---|---|"]
        lines += [f"| {c.what} | {c.expected} | {c.actual} | {'Pass' if c.ok else 'Fail'} |" for c in s.checks]
        if s.error:
            lines.append(f"| stopped | | {short(s.error)} | Fail |")
        lines.append("")
    path = RESULTS_DIR / f"system_{args.ai}_{stamp}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ai", choices=["key", "live"], default="key")
    parser.add_argument("--only", nargs="*", help="Run only these scenario IDs (e.g. ST-04 ST-05)")
    parser.add_argument("--port", type=int, default=PORT)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.ai == "live":
        print("Live mode: ST-01a with real OpenAI calls (about USD 0.25); the cost is printed at the end.")
    scenarios, info = run(args)
    path = write_results(scenarios, info, args)
    passed = all(s.passed for s in scenarios)
    if args.ai == "live" and info.get("cost_usd", 0) > LIVE_COST_LIMIT_USD:
        print(f"Cost USD {info['cost_usd']:.3f} is over the limit.")
        passed = False
    print(f"\nSaved: {path}")
    if "cost_usd" in info:
        print(f"OpenAI cost: USD {info['cost_usd']:.3f} over {info['api_calls']} requests")
    print("RESULT:", "PASS" if passed else "FAIL (" + ", ".join(s.sid for s in scenarios if not s.passed) + ")")
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
