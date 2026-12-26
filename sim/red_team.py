"""Prototype of the attacker track: a red miner designs a farm, the open miners try to find it. Not part of the subnet's pay today.

A recipe is a JSON file. Its limits are what makes it a farm: one owner, few payers, one script. Without them the best "farm" would be a crowd
of unrelated wallets, which nobody could or should find.

    python sim/red_team.py examples/red/quiet.json
    python sim/red_team.py examples/red/*.json --rounds 20

Red score = how much of the farm the best open miner misses, compared with the farms we already plant. 0 means nothing new, 1 means invisible.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sybil_sieve import baseline  # noqa: E402
from sybil_sieve.generator import ACTIONS, CEX, PROGRAMS, World, addr, make_world  # noqa: E402

LIMITS = dict(size=(10, 60), payers=(1, 4), amount_spread=(0.0, 0.5), pay_window=(1, 10_000), start_window=(1, 10_000), steps=(3, 10), step_gap=(1, 2_000), decoys=(0.0, 1.0), skip=(0.0, 0.3), sweep=(0.0, 1.0))
WHOLE = ("size", "payers", "pay_window", "start_window", "steps", "step_gap")


def check(recipe: dict) -> dict:
    if not isinstance(recipe, dict) or set(recipe) != set(LIMITS):
        raise ValueError(f"A recipe needs exactly these fields: {', '.join(LIMITS)}.")
    for k, (lo, hi) in LIMITS.items():
        v = recipe[k]
        if isinstance(v, bool) or not isinstance(v, int if k in WHOLE else (int, float)) or not lo <= v <= hi:
            raise ValueError(f"{k} must be {'a whole number' if k in WHOLE else 'a number'} from {lo} to {hi}.")
    return recipe


def plant(world: World, rng: random.Random, r: dict, start: int) -> list[str]:
    """Adds one farm that follows the recipe. Decoys are extra steps, skip leaves steps out, sweep sends the rest back to the owner."""
    owner, hubs = addr(rng), [addr(rng) for _ in range(r["payers"])]
    world.txs.append(dict(slot=start, src=rng.choice(CEX), dst=owner, amount=float(r["size"] * 2), program="system", action="transfer"))
    world.txs += [dict(slot=start + 1, src=owner, dst=h, amount=round(r["size"] * 2 / len(hubs), 3), program="system", action="transfer") for h in hubs]
    script, base, ws = [(rng.choice(PROGRAMS), rng.choice(ACTIONS)) for _ in range(r["steps"])], rng.uniform(0.05, 0.5), []
    for _ in range(r["size"]):
        w = addr(rng)
        ws.append(w)
        world.labels[w], world.kind[w], world.cluster[w] = 1, "red", "red"
        slot = start + 2 + rng.randrange(r["pay_window"])
        world.txs.append(dict(slot=slot, src=rng.choice(hubs), dst=w, amount=round(base * (1 + rng.uniform(-1, 1) * r["amount_spread"]), 4), program="system", action="transfer"))
        slot += rng.randrange(r["start_window"])
        for prog, act in script:
            slot += 1 + rng.randrange(r["step_gap"])
            if rng.random() < r["decoys"]:
                world.txs.append(dict(slot=slot, src=w, dst=(p := rng.choice(PROGRAMS)), amount=round(rng.uniform(0.001, 0.05), 4), program=p, action=rng.choice(ACTIONS)))
                slot += 1 + rng.randrange(r["step_gap"])
            if rng.random() >= r["skip"]:
                world.txs.append(dict(slot=slot, src=w, dst=prog, amount=round(base * 0.5, 4), program=prog, action=act))
        if rng.random() < r["sweep"]:
            world.txs.append(dict(slot=slot + 5, src=w, dst=owner, amount=round(base * 0.4, 4), program="system", action="transfer"))
    return ws


def play(recipe: dict, rounds: int = 12, secret: str = "red") -> dict:
    """Share of the farm each open miner misses at a cut-off where it wrongly flags 1 in 20 honest wallets."""
    miss = {m: [] for m in ("graph", "baseline")}
    known = []
    for k in range(rounds):
        rng = random.Random(f"{secret}:{k}")
        world = make_world(rng.randrange(2**40), n_humans=160, n_clusters=6, n_human_groups=4)
        red = set(plant(world, rng, recipe, rng.randrange(20_000)))
        world.txs.sort(key=lambda t: t["slot"])
        ws = list(world.labels)
        for m in miss:
            p, _ = baseline.predict(ws, world.txs, two_hop=m == "graph")
            cut = np.quantile([p[w] for w in ws if not world.labels[w]], 0.95)
            miss[m].append(np.mean([p[w] <= cut for w in red]))
            if m == "graph":
                known.append(np.mean([p[w] <= cut for w in ws if world.labels[w] and w not in red]))
    missed = {m: float(np.mean(v)) for m, v in miss.items()}
    base = float(np.mean(known))
    return dict(missed=missed, known_farms_missed=base, score=max(0.0, (min(missed.values()) - base) / (1 - base)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("recipes", nargs="+", type=Path)
    ap.add_argument("--rounds", type=int, default=12)
    ap.add_argument("--secret", default="red")
    a = ap.parse_args()
    for f in a.recipes:
        try:
            r = play(check(json.loads(f.read_text())), a.rounds, a.secret)
        except (OSError, ValueError) as e:
            sys.exit(f"{f.name}: {e}")
        print(f"{f.stem:<12} red score {r['score']:.2f}   missed by graph {r['missed']['graph']:.0%}, by baseline {r['missed']['baseline']:.0%}   (our own farms: {r['known_farms_missed']:.0%})")


if __name__ == "__main__":
    main()
