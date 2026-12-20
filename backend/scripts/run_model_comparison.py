"""Run the development sets with one model, one set after another: the six comparison sets (docs/DECISIONS.md,
"AI evaluation history") and the later hold-outs that became development data (Madarij, Wiqaa; used from v11.4 on).

Each set runs 3 times, exactly as scripts.evaluate_test_set would on its own, and writes its two CSV files to
results/. The criteria were written before any Claude run; do not change the prompt between models.

Run from backend/:  python -m scripts.run_model_comparison --model claude-sonnet-5-5
"""
import argparse
import subprocess
import sys

SETS = [  # (name, data room PDF, test set)
    ("Munjid", "data/tests/munjid/Munjid_data_room.pdf", "data/tests/munjid_test_set.json"),
    ("Barqan", "data/tests/holdout/Holdout_data_room.pdf", "data/tests/holdout_test_set.json"),
    ("Rimaal", "data/tests/holdout3/Holdout_data_room.pdf", "data/tests/holdout3_test_set.json"),
    ("Nibras", "data/tests/holdout2/Holdout_data_room.pdf", "data/tests/holdout2_test_set.json"),
    ("Rafeef", "data/tests/holdout4/Holdout_data_room.pdf", "data/tests/holdout4_test_set.json"),
    ("Murooj", "data/tests/holdout5/Holdout_data_room.pdf", "data/tests/holdout5_test_set.json"),
    ("Madarij", "data/tests/holdout6/Holdout_data_room.pdf", "data/tests/holdout6_test_set.json"),
    ("Wiqaa", "data/tests/holdout7/Holdout_data_room.pdf", "data/tests/holdout7_test_set.json"),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--only", help="Comma-separated set names, for example Nibras,Murooj (after an interruption)")
    parser.add_argument("--repeat", default="3", help="Runs per case (1 for the single-run regression, v11.2)")
    parser.add_argument("--workers", default="4", help="Parallel calls; lower it if the API answers 429")
    args = parser.parse_args()
    wanted = {s.strip().lower() for s in args.only.split(",")} if args.only else None
    for name, pdf, test_set in SETS:
        if wanted and name.lower() not in wanted:
            continue
        print(f"\n===== {name} with {args.model} =====", flush=True)
        done = subprocess.run([sys.executable, "-m", "scripts.evaluate_test_set", "--pdf", pdf, "--test-set", test_set,
                               "--repeat", args.repeat, "--model", args.model, "--workers", args.workers], check=False)
        if done.returncode != 0:
            sys.exit(f"{name} stopped (exit {done.returncode}). Fix the error, then rerun with --only {name},...")


if __name__ == "__main__":
    main()
