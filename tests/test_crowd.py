"""Strangers in a rush hour are not a farm. A burst in a quiet stretch is."""
import json
import random
from pathlib import Path

from thresh import baseline


def world(per_slot, burst):
    rng, txs, wallets = random.Random(4), [], []
    for i in range(300):
        w = f"p{i}"
        wallets.append(w)
        txs.append(dict(slot=int(i / per_slot), src=w, dst="app", amount=0.0, program=f"app{rng.randrange(400)}", action=f"do{rng.randrange(9)}"))
    middle = int(150 / per_slot)
    for i in range(burst):
        wallets.append(f"f{i}")
        txs.append(dict(slot=middle, src=f"f{i}", dst="app", amount=0.0, program=f"app{rng.randrange(400)}", action=f"do{rng.randrange(9)}"))
    return wallets, sorted(txs, key=lambda t: t["slot"])


def test_a_busy_chain_does_not_link_strangers():
    w, t = world(per_slot=5, burst=0)
    plain, fair = (baseline.predict(w, t, two_hop=True, crowd=c)[0] for c in (False, True))
    assert sum(p >= 0.5 for p in plain.values()) > 250
    assert sum(p >= 0.5 for p in fair.values()) < 15


def test_a_burst_in_a_quiet_stretch_still_counts():
    w, t = world(per_slot=0.05, burst=20)
    p, why = baseline.predict(w, t, two_hop=True, crowd=True)
    quiet = sorted(v for k, v in p.items() if k.startswith("p"))[150]
    assert all(p[f"f{i}"] > 0.4 > 3 * quiet and why[f"f{i}"] == "SAME_SLOT" for i in range(20))   # one clue alone stays just under the line


def test_the_file_the_browser_is_compared_with_is_current():
    f = json.loads((Path(__file__).parent / "crowd.json").read_text())
    p, _ = baseline.predict(f["wallets"], f["txs"], two_hop=True, crowd=True)
    assert [p[w] for w in f["wallets"]] == f["p"]
