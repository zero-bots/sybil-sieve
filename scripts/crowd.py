"""Does measuring the same-moment clue against local crowding help on real wallets?

The LayerZero test showed the problem: on a busy chain many strangers start in the same half minute. The correction (thresh.baseline.unusual)
has two settings, the size of the neighbourhood and the margin above chance. They were picked on the even-numbered batches of both lists.
The odd-numbered batches were not used for the choice, and are the ones to read. Needs the files hop_track.py and l0_track.py download.

    PYTHONPATH=.:scripts python scripts/crowd.py       # writes results/crowd.json, totals only
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor

import hop_track
import l0_track
import numpy as np

from thresh import baseline, reward

KINDS = {"before": {}, "after": dict(crowd=True)}


def score(b):
    y, ws, txs = b
    return y, {k: np.array([p[w] for w in ws]) for k, kw in KINDS.items() for p in [baseline.predict(ws, txs, two_hop=True, **kw)[0]]}


def load(name):
    if name == "hop":
        return hop_track.build()
    with ProcessPoolExecutor(2) as ex:
        lab = l0_track.labels(ex)
    return l0_track.build(lab)[0]


def one(name):
    with ProcessPoolExecutor(2) as ex:
        done, rng, res = list(ex.map(score, load(name))), np.random.default_rng(1), {}
    for part, rows in (("chosen_on", done[::2]), ("held_out", done[1::2])):
        res[part] = dict(wallets=sum(len(y) for y, _ in rows))
        for k in KINDS:
            auc = np.array([reward.auc(p[k], y) for y, p in rows])
            Y, F = np.concatenate([y for y, _ in rows]), np.concatenate([p[k] for _, p in rows]) >= 0.5
            boot = auc[rng.integers(0, len(auc), (5000, len(auc)))].mean(1)
            res[part][k] = dict(auc=float(auc.mean()), interval=np.quantile(boot, (.025, .975)).tolist(), listed=float(F[Y == 1].mean()), others=float(F[Y == 0].mean()))
    return res


if __name__ == "__main__":
    out = hop_track.ROOT / "results" / "crowd.json"
    if len(sys.argv) > 1:      # one list at a time, so both can run side by side
        out.with_name(f"crowd_{sys.argv[1]}.json").write_text(json.dumps(one(sys.argv[1]), indent=1) + "\n")
    else:
        out.write_text(json.dumps({n: one(n) for n in ("hop", "l0")}, indent=1) + "\n")
