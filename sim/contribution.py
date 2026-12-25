"""Clone farms under the old payout (rank decay) and the new one (contribution), through ValidatorCore.

Each scenario runs 40 rounds, planted and delayed labels included, on several challenge secrets. The result is the
average share of miner emission over the last 20 rounds. "x1" is what the operator earns with one hotkey against
the same rivals, so farm / x1 is the gain from running clones. Writes results/CONTRIBUTION.md and .json.

    python sim/contribution.py
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sybil_sieve import baseline  # noqa: E402
from sybil_sieve.challenge import build_challenge  # noqa: E402
from sybil_sieve.validator_core import ValidatorCore  # noqa: E402

ROUNDS, LAST, SECRETS = 40, 20, ("attack", "s1", "s2", "s3", "s4", "s5", *(f"fresh{i}" for i in range(6)))
MODELS = {"graph": dict(two_hop=True), "baseline": {}, "slot": dict(only="SAME_SLOT"),
          "fund": dict(only="FUNDING_TREE", two_hop=True), "script": dict(only="SAME_SCRIPT")}


def noise(sd):
    return lambda v, k, rng: np.clip(v + rng.normal(0, sd, len(v)), 0, 1)


def temperature(v, k, rng):
    """A smooth remap of every probability: no noise, but not a near-copy either."""
    z = np.log(np.clip(v, .001, .999) / (1 - np.clip(v, .001, .999))) * (0.3 + 0.35 * k)
    return 1 / (1 + np.exp(-z))


def flips(v, k, rng):
    """Copy, then answer 0.5 on a random fifth of the wallets."""
    return np.where(rng.random(len(v)) < 0.2, 0.5, v)


# name: (rival models, copied model, number of clones, disguise)
FARMS = {f"runner-up, {n} clones, noise sd {sd}": (["graph"], "baseline", n, noise(sd))
         for n, sd in ((3, 0.0), (3, 0.1), (3, 0.2), (3, 0.3), (19, 0.1), (19, 0.2))}
FARMS |= {f"leader, {n} clones, noise sd {sd}": (["baseline"], "graph", n, noise(sd)) for n, sd in ((3, 0.1), (3, 0.2), (19, 0.2))}
FARMS |= {f"specialist, {n} clones, noise sd {sd}": (["slot", "script"], "fund", n, noise(sd)) for n, sd in ((3, 0.1), (3, 0.2), (19, 0.2))}
FARMS |= {"specialist, 3 clones, remapped": (["slot", "script"], "fund", 3, temperature),
          "specialist, 3 clones, 20% blanked": (["slot", "script"], "fund", 3, flips)}
FARMS["specialist, 2 clones, opposite noise"] = (["slot", "script"], "fund", 2, None)   # handled in shares()
# one operator with several really different models: not clones, and not prevented
SPLIT = (["slot", "baseline"], "graph", ["fund", "script"])
HONEST = {"three specialists": ["fund", "slot", "script"], "general models": ["graph", "baseline", "slot"]}


def world(secret):
    out = []
    for r in range(ROUNDS):
        ch = build_challenge(secret, r)
        v = {}
        for name, kw in MODELS.items():
            p, _ = baseline.predict(ch.addresses, ch.txs, **kw)
            v[name] = np.array([p[a] for a in ch.addresses])
        out.append((ch, v))
    return out


def shares(w, payout, rows, seed):
    """rows: list of (hotkey, model, disguise or None). Mean weight per hotkey over the last rounds."""
    core, rng, got = ValidatorCore(payout=payout), np.random.default_rng(seed), []
    hks = [r[0] for r in rows]
    opposite = {}
    for ch, v in w:
        ans = []
        for k, (_, model, disguise) in enumerate(rows):
            if disguise == "opposite":       # clone 1 adds noise, clone 2 subtracts the same noise
                n = opposite.pop(ch.round, None)
                if n is None:
                    n = opposite[ch.round] = rng.normal(0, 0.2, len(v[model]))
                else:
                    n = -n
                p = np.clip(v[model] + n, 0, 1)
            else:
                p = v[model] if disguise is None else disguise(v[model], k, rng)
            ans.append({"predictions": dict(zip(ch.addresses, p.tolist())), "reasons": {}})
        core.step(ch, hks, ans, list(range(len(rows))))
        got.append(core.weights(hks))
    return np.mean(got[-LAST:], 0)


def leader_copied(w, payout, case, sd):
    """Another operator copies the leader. Mean weight over the last rounds: (leader, all copiers).
    A: three new hotkeys, B: an older weak miner, both from round 10. D: the leader itself is new at round 10
    and an established miner copies it from its first round."""
    rows = {"A": [("leader", "graph", 0), ("baseline", "baseline", 0), *((f"copier{k}", "slot", 10) for k in range(3))],
            "B": [("copier", "slot", 0), ("baseline", "baseline", 0), ("leader", "graph", 0)],
            "D": [("copier", "baseline", 0), ("slot", "slot", 0), ("leader", "graph", 10)]}[case]
    core, rng, got = ValidatorCore(payout=payout), np.random.default_rng(7), []
    for ch, v in w:
        act = [(i, r) for i, r in enumerate(rows) if ch.round >= r[2]]
        ans = []
        for _, (hk, model, _) in act:
            p = v[model]
            if hk.startswith("copier") and ch.round >= 10:
                p = np.clip(v["graph"] + (rng.normal(0, sd, len(p)) if sd else 0), 0, 1)
            ans.append({"predictions": dict(zip(ch.addresses, p.tolist())), "reasons": {}})
        hks = [r[0] for _, r in act]
        core.step(ch, hks, ans, [i for i, _ in act])
        weights = dict(zip(hks, core.weights(hks)))
        got.append((weights.get("leader", 0.0), sum(x for h, x in weights.items() if h.startswith("copier"))))
    return np.mean(got[-LAST:], 0).tolist()


def one(secret):
    w, res = world(secret), {}
    for payout in ("record", "contribution"):
        for name, (rivals, copied, n, disguise) in FARMS.items():
            base = [(m, m, None) for m in rivals] + [("own", copied, None)]
            solo = shares(w, payout, base, 7)[-1]
            farm = shares(w, payout, base + [(f"c{k}", copied, disguise or "opposite") for k in range(n)], 7)
            res[f"{payout}|{name}"] = (float(solo), float(farm[len(rivals):].sum()), float(farm[len(rivals)]))
        rivals, main_model, extra = SPLIT
        base = [(m, m, None) for m in rivals] + [("own", main_model, None)]
        res[f"{payout}|split"] = (float(shares(w, payout, base, 7)[-1]),
                                  float(shares(w, payout, base + [("x" + m, m, None) for m in extra], 7)[len(rivals):].sum()))
        for case in "ABD":
            for sd in (0.0, 0.1):
                res[f"{payout}|copied {case} {sd}"] = leader_copied(w, payout, case, sd)
        for name, models in HONEST.items():
            res[f"{payout}|{name}"] = shares(w, payout, [(m, m, None) for m in models], 7).tolist()
    return res


def main():
    with ProcessPoolExecutor(4) as ex:
        runs = list(ex.map(one, SECRETS))
    avg = {k: np.mean([r[k] for r in runs], 0).tolist() for k in runs[0]}
    (ROOT / "results" / "contribution.json").write_text(json.dumps(dict(secrets=SECRETS, mean=avg, runs=runs), indent=1))
    md = ["# Contribution payout vs clone farms (generated by sim/contribution.py; do not edit by hand)", "",
          f"{len(SECRETS)} challenge secrets, {ROUNDS} rounds each, through the validator's own code. Numbers are shares of miner "
          f"emission, averaged over the last {LAST} rounds. One operator owns the copied model and all its clones.", "",
          "| farm | old: one hotkey | old: farm | new: one hotkey | new: farm | new: worst secret, farm minus one hotkey |", "|---|---|---|---|---|---|"]
    for name in FARMS:
        o, c = avg[f"record|{name}"], avg[f"contribution|{name}"]
        worst = max(r[f"contribution|{name}"][1] - r[f"contribution|{name}"][0] for r in runs)
        md.append(f"| {name} | {o[0]:.3f} | {o[1]:.3f} | {c[0]:.3f} | {c[1]:.3f} | {worst:+.3f} |")
    o, c = avg["record|split"], avg["contribution|split"]
    md += ["", f"Known limit, really different models: an operator running graph plus two other models earns {c[1]:.3f} against "
           f"{c[0]:.3f} with graph alone (old payout: {o[1]:.3f} against {o[0]:.3f}). Those models add information, so they are paid."]
    md += ["", "Someone else copies the leader (share of emission: leader / all copiers). A: three new hotkeys from round 10. "
           "B: an older, weaker miner from round 10. D: the leader is new at round 10 and an established miner copies it at once.", "",
           "| case | noise sd | old: leader / copiers | new: leader / copiers |", "|---|---|---|---|"]
    for case in "ABD":
        for sd in (0.0, 0.1):
            o, c = avg[f"record|copied {case} {sd}"], avg[f"contribution|copied {case} {sd}"]
            md.append(f"| {case} | {sd} | {o[0]:.3f} / {o[1]:.3f} | {c[0]:.3f} / {c[1]:.3f} |")
    md += ["", "Honest miners only:", "", "| population | miner | old | new |", "|---|---|---|---|"]
    for name, models in HONEST.items():
        for i, m in enumerate(models):
            md.append(f"| {name} | {m} | {avg[f'record|{name}'][i]:.3f} | {avg[f'contribution|{name}'][i]:.3f} |")
    (ROOT / "results" / "CONTRIBUTION.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))
    gains = [r[f"contribution|{n}"][1] - r[f"contribution|{n}"][0] for r in runs for n in FARMS]
    print("largest gain in one run", max(gains), "largest mean gain",
          max(avg[f"contribution|{n}"][1] - avg[f"contribution|{n}"][0] for n in FARMS))


if __name__ == "__main__":
    main()
