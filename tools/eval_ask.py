"""Evaluate 'Ask your data' against 25 questions with hand-computed answers on a seeded database.

    python tools/eval_ask.py --mock       # checks the harness: feeds the expected SQL through the full
                                          # pipeline (safety check, read-only run, comparison). Free.
    python tools/eval_ask.py              # measures the real model (config.ASK_MODEL). Costs about US$0.001/question.

Writes reports/ask_eval_<date>.md with accuracy, every failure, average cost and latency.
"""
import argparse
import json
import statistics
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from seed_ask_db import seed  # noqa: E402

import config  # noqa: E402
from analytics import ask  # noqa: E402
from analytics.evaluate import compare  # noqa: E402

EVAL_FILE = ROOT / "tests" / "eval_ask.jsonl"
DB = ROOT / "reports" / "ask_eval.db"


def load_cases(path=EVAL_FILE):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def run(mock=False, limit=None, model=None):
    seed(DB)
    cases = load_cases()[:limit] if limit else load_cases()
    results = []
    for c in cases:
        expected, _ = ask.run_sql(c["sql"], DB, mock=False)
        t0 = time.monotonic()
        r = ask.ask(c["question"], mock=False, data_mock=False, db_path=DB, model=model,
                    oracle_sql=c["sql"] if mock else None)
        ok, why = (False, r["error"] or "not answered") if (r["error"] or not r["answerable"]) else \
            compare(expected, r["rows"], c["match"])
        results.append({"id": c["id"], "question": c["question"], "match": c["match"], "ok": ok, "why": why,
                        "sql": r["sql"], "repaired": r.get("repaired"), "latency_s": round(time.monotonic() - t0, 2),
                        "cost": (r["usage"] or {}).get("cost", 0.0), "usage": r["usage"]})
        print(f"{'PASS' if ok else 'FAIL'} #{c['id']:>2} [{c['match']:8}] {c['question']}" + ("" if ok else f"\n      -> {why}"))
    return results


def report(results, mock):
    n = len(results)
    passed = sum(r["ok"] for r in results)
    acc = passed / n * 100 if n else 0
    costs = [r["cost"] for r in results]
    lat = [r["latency_s"] for r in results]
    mode = "harness check (mock: expected SQL fed through the pipeline)" if mock else f"model {config.ASK_MODEL}"
    lines = [f"# Ask your data: evaluation {date.today().isoformat()}", "",
             f"- Mode: {mode}", f"- **Accuracy: {passed}/{n} = {acc:.0f}%**",
             f"- Average cost per question: US${statistics.mean(costs):.5f} (total US${sum(costs):.4f})",
             f"- Average latency: {statistics.mean(lat):.2f}s (max {max(lat):.2f}s)",
             f"- Self-repaired queries: {sum(bool(r['repaired']) for r in results)}", "",
             "Each answer is compared by values with the result of hand-written SQL on a seeded database "
             "(tools/seed_ask_db.py); see analytics/evaluate.py for the match rules.", "",
             "| # | Question | Match | Result | Cost | Latency |", "|---|---|---|---|---|---|"]
    for r in results:
        lines.append(f"| {r['id']} | {r['question']} | {r['match']} | {'pass' if r['ok'] else 'FAIL'} | "
                     f"${r['cost']:.5f} | {r['latency_s']:.2f}s |")
    fails = [r for r in results if not r["ok"]]
    if fails:
        lines += ["", "## Failures", ""]
        for r in fails:
            lines += [f"### #{r['id']} {r['question']}", f"- Why: {r['why']}", "```sql", r["sql"] or "(none)", "```", ""]
    out = ROOT / "reports" / f"ask_eval_{date.today().isoformat()}{'_mock' if mock else ''}.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nAccuracy {passed}/{n} = {acc:.0f}% · avg cost US${statistics.mean(costs):.5f} · "
          f"avg latency {statistics.mean(lat):.2f}s\nSaved {out.relative_to(ROOT)}")
    return acc, out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mock", action="store_true", help="harness check only (no AI calls, free)")
    ap.add_argument("--limit", type=int, help="only the first N questions")
    ap.add_argument("--model", help="override config.ASK_MODEL")
    a = ap.parse_args()
    if not a.mock and not config.ANTHROPIC_API_KEY:
        sys.exit("ANTHROPIC_API_KEY is missing in .env; run with --mock for the free harness check.")
    report(run(a.mock, a.limit, a.model), a.mock)
