"""Would your model get paid? Scores it against the open miners with the validator's own code, no chain needed.

    python sim/try_model.py my_model.py            # the file must define predict(addresses, txs)
    python sim/try_model.py                        # tries the example from the docs

predict() gets the wallet list and the transactions (dicts with slot, src, dst, amount, program, action, sorted by
slot) and returns {wallet: P(bot)} or ({wallet: P(bot)}, {wallet: reason}).
"""
from __future__ import annotations

import argparse
import runpy
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sybil_sieve import baseline  # noqa: E402
from sybil_sieve.challenge import build_challenge  # noqa: E402
from sybil_sieve.validator_core import ValidatorCore  # noqa: E402

RIVALS = {"graph": dict(two_hop=True), "baseline": {}, "slot_only": dict(only="SAME_SLOT")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("model", nargs="?", default=str(ROOT / "examples" / "my_model.py"))
    ap.add_argument("--rounds", type=int, default=30)
    ap.add_argument("--secret", default="try", help="change it to get other challenges")
    ap.add_argument("--difficulty", type=float, default=0.4)
    a = ap.parse_args()
    predict = runpy.run_path(a.model)["predict"]
    names, core, skills, bad = ["yours", *RIVALS], ValidatorCore(), [], 0
    for r in range(a.rounds):
        ch = build_challenge(a.secret, r, difficulty=a.difficulty)
        out = predict(list(ch.addresses), [dict(t) for t in ch.txs])
        mine = out[0] if isinstance(out, tuple) else out
        answers = [dict(predictions=mine)] + [dict(predictions=baseline.predict(ch.addresses, ch.txs, **kw)[0]) for kw in RIVALS.values()]
        step = core.step(ch, names, answers)
        skills.append(step["now"]["skill"])
        bad += not step["valid"][0]
    print(f"{a.rounds} rounds, difficulty {a.difficulty}")
    for n, s, w in zip(names, np.mean(skills, 0), core.weights(names)):
        print(f"  {n:<10} skill {s:.3f}   share of pay {w:6.1%}")
    if bad:
        print(f"{bad} answers were rejected: return a number from 0 to 1 for every wallet.")
    elif core.weights(names)[0] < 0.01:
        print("Not paid yet: the combined answer of the other miners already covers what your model knows.")


if __name__ == "__main__":
    main()
