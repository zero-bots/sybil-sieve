"""Recompute Sybil Sieve weights from published round files, with no chain access and no secrets.

Each round file carries the revealed challenge seed and every miner's answer. This rebuilds every
challenge, replays the validator's scoring from an empty state, and checks each published SetWeights
vector against the recomputed one.

    python scripts/verify_rounds.py --rounds logs/localnet/rounds --log logs/localnet/rounds.jsonl
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sybil_sieve.challenge import build_challenge  # noqa: E402
from sybil_sieve.validator_core import ValidatorCore  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rounds", required=True, help="folder of round_NNNNN.json files")
    ap.add_argument("--log", required=True, help="validator jsonl with set_weights entries")
    ap.add_argument("--tol", type=float, default=1e-9)
    a = ap.parse_args()
    files = sorted(Path(a.rounds).glob("round_*.json"))
    sets = {}
    for line in Path(a.log).read_text().splitlines():
        r = json.loads(line) if line.strip() else {}
        if "set_weights" in r:
            sets[r["set_weights"]["round"]] = r["set_weights"]
    core, checked, worst = None, 0, 0.0
    for f in files:
        rd = json.loads(f.read_text())
        core = core or ValidatorCore(payout=rd.get("payout", "even"))  # files written before 23 Dec 2026 used the even split
        ch = build_challenge(rd["seed"], rd["round"], batch_size=rd["batch"], difficulty=rd["difficulty"])
        core.step(ch, rd["hotkeys"], rd["answers"], rd.get("reg_blocks"))
        sw = sets.get(rd["round"])
        if sw:
            mine = core.weights(sw["hotkeys"])
            d = float(np.max(np.abs(np.asarray(mine) - np.asarray(sw["weights"])))) if len(mine) else 0.0
            worst = max(worst, d)
            checked += 1
            print(f"round {rd['round']:>4}: published {np.round(sw['weights'], 4).tolist()} recomputed {np.round(mine, 4).tolist()} "
                  f"{'MATCH' if d <= a.tol else 'MISMATCH'}")
    print(f"{len(files)} rounds replayed, {checked} weight sets checked, max diff {worst:.2e}")
    return 0 if checked and worst <= a.tol else 1


if __name__ == "__main__":
    raise SystemExit(main())
