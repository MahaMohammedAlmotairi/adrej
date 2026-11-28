"""A test server with one completed analysis of the synthetic Rimaal test company, for the browser checks.

Rimaal (data/tests/holdout3) is synthetic test data: never use real company files here. The server uses a
temporary database, upload folder and encryption key (scripts/test_server.py), so adrej.db, backend/uploads/ and
your own servers on 8000/5173 are never touched.

Run from backend/ with the venv active, in its own terminal (it keeps serving until you press Ctrl+C):

    python -m scripts.live_run              # free: the model step returns Rimaal's answer-key statuses (no quotes)
    python -m scripts.live_run --ai live    # real OpenAI calls (about USD 0.5-1) for the first analysis only

It signs up a test account (company name with characters that are invalid in file names, to check the PDF name),
accepts the policy, answers the readiness questions, uploads Rimaal's 13 PDFs, runs one analysis, then a second one
(always free, market value and public float left empty, as in ST-01b) so ui_check can switch analyses, and writes
results/ui/live_state.json (port, session token, both assessment ids). Then run the checks in a second terminal:
python -m scripts.ui_check
"""

import argparse
import json
import shutil
import signal
import sys
import tempfile
import time
from pathlib import Path

from scripts import test_server  # first: sets the console email backend and a temporary key

import httpx2 as httpx  # noqa: E402  (the project pins httpx2; same API)

from app.database import BACKEND_DIR  # noqa: E402
from app.services import ai_evaluation  # noqa: E402
from scripts.system_test import DummyClient, KeyStub, load_key  # noqa: E402

STATE_DIR = BACKEND_DIR / "results" / "ui"
STATE_FILE = STATE_DIR / "live_state.json"
EMAIL = "rimaal-ui-check@example.com"
PASSWORD = "correct-horse-battery-9"
COMPANY_NAME = 'شركة رمال للصناعات التغليفية: "اختبار"/التحقق'


def _stop(signum, frame):
    raise KeyboardInterrupt


def run_assessment(api: httpx.Client, ai: str) -> tuple[int, dict]:
    """Starts an analysis of the uploaded documents and waits until it is no longer in progress."""
    started = time.time()
    assessment_id = api.post("/assessments").json()["id"]
    while (body := api.get(f"/assessments/{assessment_id}").json())["status"] == "in_progress":
        time.sleep(1 if ai == "key" else 5)
    print(f"assessment {assessment_id}: {body['status']} in {time.time() - started:.0f}s, "
          f"score {body['overall_score']} ({body['readiness_level']}), --ai {ai}", flush=True)
    return assessment_id, body


def main() -> int:
    # Ctrl+C (SIGINT) and `kill` (SIGTERM) both stop the server and clean up. SIGINT is set explicitly because a
    # process started in the background inherits it as ignored.
    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--ai", choices=["key", "live"], default="key",
                        help="key (default, free): answer-key statuses; live: real OpenAI calls")
    parser.add_argument("--port", type=int, default=8795, help="never 8000 (your own server)")
    args = parser.parse_args()

    if args.ai == "key":
        ai_evaluation.openai_client = lambda: DummyClient()  # refuses every call, so nothing reaches OpenAI
        ai_evaluation.evaluate_requirement = KeyStub(load_key())
    elif ai_evaluation.openai_client() is None:
        sys.exit("--ai live needs OPENAI_API_KEY in backend/.env")

    work = Path(tempfile.mkdtemp(prefix="adrej-ui-"))
    (work / "uploads").mkdir()
    factory = test_server.temporary_database(work)
    inbox = test_server.OtpInbox().attach()
    server = test_server.start_server(factory, work / "uploads", args.port)
    company, files = test_server.load_company("holdout3")

    api = httpx.Client(base_url=f"http://127.0.0.1:{args.port}", timeout=120)
    reg = api.post("/auth/register", json={"email": EMAIL, "password": PASSWORD, "company_name": COMPANY_NAME})
    if reg.status_code != 201:
        sys.exit(f"register: {reg.status_code} {reg.text}")
    session = api.post("/auth/verify-otp",
                       json={"challenge_id": reg.json()["challenge_id"], "code": inbox.codes[-1]}).json()
    token, company_id = session["token"], session["company"]["id"]
    api.headers["Authorization"] = f"Bearer {token}"
    if test_server.accept_policy(api).status_code != 200:
        sys.exit("could not accept the policy")

    answers = test_server.profile_answers(company, "holdout3")
    answers["expected_market_value"] = 300_000_000
    answers["public_ownership_percentage"] = 30
    if api.put("/profile", json=answers).status_code != 200:
        sys.exit("could not save the readiness answers")

    by_type: dict[str, list[Path]] = {}
    for doc_type, path in files:
        by_type.setdefault(doc_type, []).append(path)
    for doc_type, paths in by_type.items():
        r = api.post(f"/companies/{company_id}/documents", data={"document_type": doc_type},
                     files=[("file", (p.name, p.read_bytes(), "application/pdf")) for p in paths])
        if r.status_code != 201:
            sys.exit(f"upload {doc_type}: {r.status_code} {r.text}")
    print(f"uploaded {sum(len(p) for p in by_type.values())} test files ({len(by_type)} document types)", flush=True)

    assessment_id, body = run_assessment(api, args.ai)
    second_id, second = None, None
    if body["status"] == "completed":
        # A second analysis, so ui_check can switch analyses (the filters must start over). Always free, also with
        # --ai live, and different from the first: market value and public float left empty, as in ST-01b.
        ai_evaluation.openai_client = lambda: DummyClient()
        ai_evaluation.evaluate_requirement = KeyStub(load_key())
        answers.update(expected_market_value=None, public_ownership_percentage=None)
        if api.put("/profile", json=answers).status_code != 200:
            sys.exit("could not save the readiness answers of the second analysis")
        second_id, second = run_assessment(api, "key")
    if body["status"] != "completed" or second["status"] != "completed":
        test_server.stop_server(server, factory)
        shutil.rmtree(work, ignore_errors=True)
        return 1

    STATE_DIR.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps({
        "port": args.port, "token": token, "assessment_id": assessment_id, "ai": args.ai,
        "overall_score": body["overall_score"], "second_assessment_id": second_id,
    }, ensure_ascii=False), encoding="utf-8")
    print(f"READY on port {args.port}. Now run: python -m scripts.ui_check   (Ctrl+C here stops the server)", flush=True)
    try:
        while True:
            time.sleep(60)
    except KeyboardInterrupt:
        pass
    finally:
        test_server.stop_server(server, factory)
        STATE_FILE.unlink(missing_ok=True)  # its token belongs to a server that no longer exists
        shutil.rmtree(work, ignore_errors=True)  # the temporary database and uploads
    return 0


if __name__ == "__main__":
    sys.exit(main())
