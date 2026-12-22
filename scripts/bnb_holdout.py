"""One-time scoring of the blind BNB holdout windows (data/bnb/holdout). The checks were fixed on the dev windows
before this ran (results/bnb/BNB.md, "Holdout plan"); do not change them after looking at the output.

Writes aggregates only: results/bnb/holdout.json.
"""
import glob
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
_s = importlib.util.spec_from_file_location("bnb_diag", ROOT / "scripts" / "bnb_diag.py")
D = importlib.util.module_from_spec(_s)
_s.loader.exec_module(D)
from sybil_sieve.strategies import STRATEGIES  # noqa: E402

HUB = 100_000  # funder/collector nonce at or above this = large service hot wallet (fixed on dev)


def score(d):
    c = d["cohort"]
    fund = D.first_funder(set(c), d["evidence"])
    fs = sorted(set(fund.values()))
    eoa = set(D.bt.eoas(fs))
    fn = dict(zip(fs, D.nonces(fs)))
    kind = {a: "none" if a not in fund else ("contract" if fund[a] not in eoa else ("hub" if fn[fund[a]] >= HUB else "eoa")) for a in c}
    cols = d["collector_list"]
    cn = dict(zip(cols, D.nonces(cols)))
    keep = {x for x in cols if cn[x] < HUB and x not in set(fs)}
    y1 = np.array([d["labels"][a] for a in c])
    y2 = np.array([int(any(t["src"] == a and t["dst"] in keep for t in d["later"])) for a in c])
    out = {"wallets": len(c), "label_v1_pos": int(y1.sum()), "label_v2_pos": int(y2.sum()),
           "collectors": len(cols), "collectors_kept_v2": len(keep)}
    for name in ("graph", "baseline", "random"):
        p, _ = STRATEGIES[name](c, d["evidence"])
        v = [p[a] for a in c]
        out[f"auc_{name}_v1"], out[f"auc_{name}_v2"] = D.auc(v, y1), D.auc(v, y2)
    hub = [1.0 if kind[a] == "hub" else 0.0 for a in c]
    out["auc_hub_funded_flag_v1"], out["auc_hub_funded_flag_v2"] = D.auc(hub, y1), D.auc(hub, y2)
    for k in ("contract", "hub", "eoa", "none"):
        ws = [i for i, a in enumerate(c) if kind[a] == k]
        if ws:
            out[f"rate_v1_{k}_funded"] = {"wallets": len(ws), "rate": round(float(y1[ws].mean()), 3)}
    return out


def main():
    res = {}
    for f in sorted(glob.glob(str(ROOT / "data" / "bnb" / "holdout" / "raw_*.json"))):
        d = json.loads(Path(f).read_text())
        res[str(d["block"])] = score(d)
    (ROOT / "results" / "bnb" / "holdout.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
