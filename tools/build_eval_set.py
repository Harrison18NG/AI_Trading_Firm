"""Build a Model lab evaluation set from frozen inputs (table eval_inputs).

    python tools/build_eval_set.py --name nov --research 10 --analyst 6     from saved paper-mode inputs
    python tools/build_eval_set.py --backfill                                  freeze past Analyst/debate fact sheets
    python tools/build_eval_set.py --demo                                      evals/sets/demo.json (mock data)

Inputs are spread across months and market regimes. The set file carries the full payloads (self-contained).
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import services as svc  # noqa: E402
from analytics import eval_sets  # noqa: E402

if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Build a Model lab eval set")
    p.add_argument("--name", help="set name (evals/sets/<name>.json)")
    p.add_argument("--research", type=int, default=10, help="number of Research snapshots")
    p.add_argument("--analyst", type=int, default=6, help="number of Analyst fact sheets")
    p.add_argument("--mock", action="store_true", help="use inputs frozen in mock mode")
    p.add_argument("--backfill", action="store_true", help="freeze past Analyst/debate fact sheets first")
    p.add_argument("--demo", action="store_true", help="write the demo set from mock data")
    a = p.parse_args()
    if a.backfill:
        print(f"Backfilled {svc.backfill_eval_inputs(a.mock)} input(s) from past Analyst/debate runs.")
    if a.demo:
        print(f"Wrote {eval_sets.save_set(eval_sets.demo_set())}")
    if a.name:
        s, path = svc.build_eval_set(a.name, a.research, a.analyst, a.mock)
        kinds = {k: sum(i["kind"] == k for i in s["inputs"]) for k in ("research", "analyst")}
        live = sum(i["live"] for i in s["inputs"])
        print(f"Wrote {path}: {kinds['research']} research + {kinds['analyst']} analyst input(s), "
              f"{live} captured live.")
        if not s["inputs"]:
            print("No frozen inputs yet: they are saved from now on by every Research / Analyst / debate run "
                  "(try --backfill for past Analyst notes).")
    if not (a.backfill or a.demo or a.name):
        p.print_help()
