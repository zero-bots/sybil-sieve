"""More questions for Hop's wallets: how sure are the numbers, do new clues help, do two models beat one, and how early is a farm visible?

Needs the files that scripts/hop_track.py downloads. Everything that is fitted is fitted on earlier batches and tested on later ones.
Writes results/hop/more.json and MORE.md. Totals only, no address.

    PYTHONPATH=.:scripts python scripts/hop_more.py
"""
import json
import math
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from hop_track import OUT, SLOT_SECONDS, build

from sybil_sieve import baseline, reward
from sybil_sieve.contribution import _predict, fit

WARM, DAY = 20, 86400 // SLOT_SECONDS
CUTS = (1, 7, 30, 60, 90)
OLD = ("siblings", "script", "slot")
NEW = {"steps in the same order": "order", "money sent to one shared address": "sink", "same odd amounts": "digits"}


def clues(ws, txs):
    """Old clues, three new ones, and how much the wallet did. No label is used."""
    f = baseline.features(ws, txs, two_hop=True)
    mine = set(ws)
    steps, sinks, odd = defaultdict(list), defaultdict(set), defaultdict(set)
    for t in txs:
        if t["src"] not in mine:
            continue
        if t["program"] == "system":
            sinks[t["dst"]].add(t["src"])
        else:
            steps[t["src"]].append((t["program"], t["action"]))
        digits = f"{t['amount']:.12g}".replace(".", "").strip("0")
        if 5 <= len(digits):
            odd[digits].add(t["src"])
    # pairs of consecutive steps, weighted by how rare they are, whatever the time between them
    pairs = {w: set(zip(s, s[1:])) for w, s in steps.items()}
    n = Counter(p for s in pairs.values() for p in s)
    order = {w: max((math.log(len(ws) / n[p]) for p in s if n[p] > 1), default=0.0) for w, s in pairs.items()}
    sink, digit = Counter(), Counter()
    for group, to in ((sinks, sink), (odd, digit)):
        for members in group.values():
            for w in members:
                to[w] = max(to[w], len(members) - 1)
    sent = Counter(t["src"] for t in txs if t["src"] in mine)
    l = math.log1p
    return np.array([[l(f[w]["siblings"]), l(f[w]["same_script"]), l(f[w]["same_slot"]), order.get(w, 0.0), l(sink[w]), l(digit[w]), l(sent[w])] for w in ws])


COL = dict(siblings=0, script=1, slot=2, order=3, sink=4, digits=5, sent=6)


def work(b):
    y, ws, txs = b
    p, _ = baseline.predict(ws, txs, two_hop=True)
    start = {}
    for t in txs:
        if t["src"] in p:
            start.setdefault(t["src"], t["slot"])
    early = {}
    for d in CUTS:   # the evidence as it stood d days after the last wallet of the batch began
        q, _ = baseline.predict(ws, [t for t in txs if t["slot"] <= max(start.values()) + d * DAY], two_hop=True)
        early[d] = np.array([q[w] for w in ws])
    return y, np.array([p[w] for w in ws]), clues(ws, txs), early


def interval(x, rng, n=5000):
    x = np.asarray(x)
    m = x[rng.integers(0, len(x), (n, len(x)))].mean(1)
    return [round(float(v), 4) for v in (x.mean(), *np.quantile(m, (0.025, 0.975)))]


def forward(runs, cols, split=False):
    """AUC per batch, fitted on the 20 batches before it. split: one model for wallets with 1 to 2 transactions, one for the rest."""
    res = []
    for i in range(WARM, len(runs)):
        X, y = np.vstack([r[2] for r in runs[i - WARM:i]]), np.concatenate([r[0] for r in runs[i - WARM:i]]).astype(float)
        T, p = runs[i][2], np.zeros(len(runs[i][0]))
        few, tfew = X[:, 6] < math.log(3.5), T[:, 6] < math.log(3.5)
        for a, b in ((few, tfew), (~few, ~tfew)) if split else ((slice(None), slice(None)),):
            if len(T[b]):
                p[b] = _predict(fit(X[a][:, cols], y[a]), T[b][:, cols])
        res.append(reward.auc(p, runs[i][0]))
    return np.array(res)


def main():
    batches, rng = build(), np.random.default_rng(1)
    with ProcessPoolExecutor(4) as ex:
        runs = list(ex.map(work, batches))
    y, p = [r[0] for r in runs], [r[1] for r in runs]
    sure = dict(auc=interval([reward.auc(a, b) for a, b in zip(p, y)], rng),
                caught=interval([(a[b == 1] >= .5).mean() for a, b in zip(p, y)], rng), wrong=interval([(a[b == 0] >= .5).mean() for a, b in zip(p, y)], rng))
    old = [COL[c] for c in OLD]
    base = forward(runs, old)
    tests = {"today’s three clues, fitted": base}
    for name, c in NEW.items():
        tests[f"plus {name}"] = forward(runs, old + [COL[c]])
    every = old + [COL[c] for c in NEW.values()]
    tests["plus all three"] = forward(runs, every)
    tests["all six and the number of transactions"] = forward(runs, every + [6])
    tests["the same, two models by activity"] = forward(runs, every + [6], split=True)
    fitted = {k: dict(auc=round(float(v.mean()), 4), gain=interval(v - base, rng)) for k, v in tests.items()}
    fitted["today’s miner, not fitted"] = dict(auc=round(float(np.mean([reward.auc(a, b) for a, b in list(zip(p, y))[WARM:]])), 4), gain=None)
    early = {d: dict(auc=round(float(np.mean([reward.auc(r[3][d], r[0]) for r in runs])), 4), caught=round(float(np.mean([(r[3][d][r[0] == 1] >= .5).mean() for r in runs])), 4),
                     wrong=round(float(np.mean([(r[3][d][r[0] == 0] >= .5).mean() for r in runs])), 4)) for d in CUTS}
    res = dict(batches=len(runs), tested=len(base), sure=sure, fitted=fitted, early=early)
    (OUT / "more.json").write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n")
    span = lambda v, f: f"{f(v[0])} ({f(v[1])} to {f(v[2])})"
    pct = lambda v: f"{v:.1%}"
    md = ["# Hop wallets: more questions (generated by scripts/hop_more.py)", "", "## How sure are the numbers?", "",
          "Mean over the 60 batches with a 95% interval, from drawing the batches again 5,000 times. Averages per batch differ slightly from the shares over all wallets in HOP.md.", "",
          f"- AUC {span(sure['auc'], lambda v: f'{v:.3f}')}", f"- Removed wallets caught {span(sure['caught'], pct)}", f"- Kept wallets flagged {span(sure['wrong'], pct)}", "",
          "## Do new clues help?", "", f"Each model is fitted on the 20 batches before the one it is tested on, over {len(base)} batches. The gain is against today’s three clues, fitted the same way.", "",
          "| Model | AUC | Gain, 95% interval |", "|---|---|---|",
          *(f"| {k} | {v['auc']:.3f} | {span(v['gain'], lambda x: f'{x:+.3f}') if v['gain'] and any(v['gain']) else ''} |" for k, v in fitted.items()), "",
          "## How early is a farm visible?", "", "The same miner, given only what had happened a number of days after the last wallet of the batch began.", "",
          "| Days | AUC | Removed wallets caught | Kept wallets flagged |", "|---|---|---|---|", *(f"| {d} | {v['auc']:.3f} | {pct(v['caught'])} | {pct(v['wrong'])} |" for d, v in early.items()), ""]
    (OUT / "MORE.md").write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
