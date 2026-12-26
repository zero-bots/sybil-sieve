"""Practice sets with answers, so you can build a model without running anything else.

    python sim/practice.py make --out practice --sets 5          # writes set_0.json ... and answers_0.json ...
    python sim/practice.py grade mine.json practice/answers_0.json     # mine.json is {wallet: probability}
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sybil_sieve import reward  # noqa: E402
from sybil_sieve.challenge import build_challenge  # noqa: E402


def make(out: Path, sets: int, difficulty: float, secret: str):
    out.mkdir(parents=True, exist_ok=True)
    for k in range(sets):
        ch = build_challenge(secret, k, difficulty=difficulty)
        (out / f"set_{k}.json").write_text(json.dumps(dict(version=1, round=k, addresses=ch.addresses, txs=ch.txs), separators=(",", ":")))
        (out / f"answers_{k}.json").write_text(json.dumps({w: dict(farm=int(y), kind=t) for w, y, t in zip(ch.addresses, ch.labels, ch.kind)}, separators=(",", ":")))


def grade(mine: dict, answers: dict) -> dict:
    mine = mine.get("predictions", mine)
    bad = [w for w in answers if isinstance(mine.get(w), bool) or not isinstance(mine.get(w), (int, float)) or not 0 <= mine[w] <= 1]
    if bad:
        raise ValueError(f"{len(bad)} of {len(answers)} wallets have no probability from 0 to 1. A real round would reject this answer.")
    p, y = np.array([mine[w] for w in answers], float), np.array([a["farm"] for a in answers.values()])
    kinds = sorted({a["kind"] for a in answers.values()})
    flagged = {k: float(np.mean([mine[w] >= 0.5 for w, a in answers.items() if a["kind"] == k])) for k in kinds}
    return dict(skill=reward.skill(p, y), auc=reward.auc(p, y), flagged=flagged)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="do", required=True)
    m = sub.add_parser("make")
    m.add_argument("--out", type=Path, default=Path("practice"))
    m.add_argument("--sets", type=int, default=5)
    m.add_argument("--difficulty", type=float, default=0.4)
    m.add_argument("--secret", default="practice")
    g = sub.add_parser("grade")
    g.add_argument("mine", type=Path)
    g.add_argument("answers", type=Path)
    a = ap.parse_args()
    if a.do == "make":
        make(a.out, a.sets, a.difficulty, a.secret)
        print(f"{a.sets} sets in {a.out}")
        return
    try:
        r = grade(json.loads(a.mine.read_text()), json.loads(a.answers.read_text()))
    except (OSError, ValueError) as e:
        sys.exit(str(e))
    print(f"skill {r['skill']:.3f}, AUC {r['auc']:.3f}")
    for k, v in r["flagged"].items():
        print(f"  {k:<12} {v:6.1%} flagged at 0.5")


if __name__ == "__main__":
    main()
