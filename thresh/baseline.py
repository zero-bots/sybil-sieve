"""Baseline heuristic miner: no training, three hand-weighted signals over the evidence pack.

It is deliberately simple and open: anyone can run it, so (by the copy rule) running it
unmodified earns a shared reward. Miners are expected to beat it.
"""
from __future__ import annotations

import bisect
import math
from collections import defaultdict

NEAR, AROUND = 3, 15   # slots either side: the same moment, and the neighbourhood it is compared with
REASONS = ("FUNDING_TREE", "SAME_SCRIPT", "SAME_SLOT", "HUMAN_DIVERSE")


def unusual(slots: list[int], s: int, near: int) -> float:
    """Neighbours beyond what this stretch of time would give strangers: the local rate plus two standard deviations."""
    lo, hi = max(slots[0], s - AROUND), min(slots[-1], s + AROUND)
    around = bisect.bisect_right(slots, hi) - bisect.bisect_left(slots, lo) - 1
    chance = around * (min(slots[-1], s + NEAR) - max(slots[0], s - NEAR) + 1) / (hi - lo + 1)
    return max(0.0, near - chance - 2 * math.sqrt(chance))


def features(addresses: list[str], txs: list[dict], two_hop: bool = False, crowd: bool = False) -> dict[str, dict]:
    targets = set(addresses)
    first_in: dict[str, dict] = {}
    outs: dict[str, list[dict]] = defaultdict(list)
    funded_by: dict[str, str] = {}
    for t in txs:  # txs arrive sorted by slot
        if t["action"] == "transfer" and t["dst"] not in first_in:
            first_in[t["dst"]] = t
            funded_by[t["dst"]] = t["src"]
        if t["src"] in targets and t["program"] != "system":
            outs[t["src"]].append(t)

    def root(w):  # funder, or funder's funder when two_hop is on
        f = funded_by.get(w)
        return funded_by.get(f, f) if two_hop and f in funded_by else f

    by_funder: dict[str, list[str]] = defaultdict(list)
    for w in addresses:
        if w in first_in:
            by_funder[root(w)].append(w)
    scripts = {w: tuple((t["program"], t["action"]) for t in outs[w]) for w in addresses}
    script_count: dict[tuple, int] = defaultdict(int)
    for s in scripts.values():
        if s:
            script_count[s] += 1
    first_act = {w: outs[w][0]["slot"] for w in addresses if outs[w]}
    slots = sorted(first_act.values())

    feats = {}
    for w in addresses:
        f = first_in.get(w)
        amt = f["amount"] if f else 0.0
        # siblings: same funding root AND near-equal amount (exchanges fund humans with varied amounts)
        sib = sum(1 for o in by_funder.get(root(w), []) if o != w and amt and abs(first_in[o]["amount"] - amt) <= 0.15 * amt)
        same_script = script_count[scripts[w]] - 1 if scripts[w] else 0
        if two_hop and scripts[w]:  # soft match: share >= 60% of (program, action) steps
            mine = set(scripts[w])
            same_script = max(same_script, sum(1 for o, s in scripts.items()
                                               if o != w and s and len(mine & set(s)) / len(mine | set(s)) >= 0.6))
        same_slot = 0
        if w in first_act:
            s = first_act[w]
            same_slot = bisect.bisect_right(slots, s + NEAR) - bisect.bisect_left(slots, s - NEAR) - 1
            if crowd:  # on a busy chain strangers also act in the same moment
                same_slot = unusual(slots, s, same_slot)
        diversity = len(set(scripts[w])) / max(1, len(scripts[w]))
        feats[w] = dict(siblings=sib, same_script=same_script, same_slot=same_slot, diversity=diversity)
    return feats


def predict(addresses: list[str], txs: list[dict], two_hop: bool = False, only: str | None = None, crowd: bool = False):
    feats = features(addresses, txs, two_hop=two_hop, crowd=crowd)
    preds, reasons = {}, {}
    for w, f in feats.items():
        parts = {
            "FUNDING_TREE": 1.1 * math.log1p(f["siblings"]),
            "SAME_SCRIPT": 1.2 * math.log1p(f["same_script"]),
            "SAME_SLOT": 0.8 * math.log1p(f["same_slot"]),
        }
        if only:
            parts = {k: (v if k == only else 0.0) for k, v in parts.items()}
        z = sum(parts.values()) - 2.2
        preds[w] = round(1 / (1 + math.exp(-z)), 4)
        top = max(parts, key=parts.get)
        reasons[w] = top if parts[top] > 0.5 else "HUMAN_DIVERSE"
    return preds, reasons
