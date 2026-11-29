"""Model tournament runner (same as `python main.py tournament`).

    python tools/tournament.py --set demo --dry-run            estimated cost, nothing spent
    python tools/tournament.py --set demo --mock               deterministic fake models (free)
    python tools/tournament.py --set nov --max-cost 1.50       real run, hard-capped (asks above US$2)
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import main  # noqa: E402

if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Model tournament")
    p.add_argument("--set", dest="set_name", required=True)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--max-cost", type=float, default=None)
    p.add_argument("--only", help="comma-separated contestant names or agents")
    p.add_argument("--mock", action="store_true")
    a = p.parse_args()
    main.cmd_tournament(a.mock, a.set_name, a.dry_run, a.max_cost, a.only)
