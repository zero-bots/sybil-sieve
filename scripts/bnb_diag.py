"""Why do the heuristics score below 0.5 on the BNB track? Diagnostics over the DEV pulls only (data/bnb/dev).

Prints aggregates only (no addresses). Needs current-state RPC reads (nonces, code) for funders and collectors.

    python scripts/bnb_diag.py [--split dev]
"""
from __future__ import annotations

import argparse
import glob
import json
import sys
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import importlib.util  # noqa: E402
_spec = importlib.util.spec_from_file_location("bnb_track", ROOT / "scripts" / "bnb_track.py")
bt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bt)
from sybil_sieve import baseline, reward  # noqa: E402

_nonce: dict[str, int] = {}


def nonces(addrs):
    todo = [a for a in dict.fromkeys(addrs) if a not in _nonce]
    for i in range(0, len(todo), 20):
        part = todo[i:i + 20]
        body = json.dumps([{"jsonrpc": "2.0", "id": k, "method": "eth_getTransactionCount", "params": [a, "latest"]}
                           for k, a in enumerate(part)]).encode()
        req = urllib.request.Request(bt.RPC, body, {"content-type": "application/json", "user-agent": "sybil-sieve-research"})
        for k in range(6):
            try:
                rows = json.load(urllib.request.urlopen(req, timeout=90))
                break
            except urllib.error.HTTPError as e:
                if e.code != 429 or k == 5:
                    raise
                time.sleep(2 * (k + 1))
        for r in rows:
            _nonce[part[r["id"]]] = int(r.get("result", "0x0"), 16)
        time.sleep(0.4)
    return [_nonce[a] for a in addrs]


def auc(v, y):
    return round(reward.auc(np.asarray(v, float), np.asarray(y, float)), 3)


def first_funder(cohort, evidence):
    f = {}
    for t in evidence:
        if t["dst"] in cohort and t["dst"] not in f:
            f[t["dst"]] = t["src"]
    return f


def window_stats(d):
    cohort = d["cohort"]
    cs = set(cohort)
    y = np.array([d["labels"][a] for a in cohort])
    feats = baseline.features(cohort, d["evidence"])
    out = {"wallets": len(cohort), "pos": int(y.sum())}
    out["feature_auc"] = {k: auc([feats[a][k] for a in cohort], y) for k in ("siblings", "same_script", "same_slot", "diversity")}
    p, _ = baseline.predict(cohort, d["evidence"])
    out["baseline_auc"] = auc([p[a] for a in cohort], y)

    fund = first_funder(cs, d["evidence"])
    funders = sorted(set(fund.values()))
    fn = dict(zip(funders, nonces(funders)))
    fcode = set(bt.eoas(funders))
    deg = d.get("fanout_degree", {})
    # funder kind: exchange-like hot wallet = very high nonce
    def kind(a):
        f = fund.get(a)
        if f is None:
            return "no funder seen"
        if f not in fcode:
            return "contract funder"
        n = fn[f]
        return "funder nonce >= 100k" if n >= 100_000 else ("funder nonce 1k-100k" if n >= 1000 else "funder nonce < 1k")
    rows = defaultdict(lambda: [0, 0])
    for a, yy in zip(cohort, y):
        rows[kind(a)][0] += 1
        rows[kind(a)][1] += int(yy)
    out["by_funder_kind"] = {k: {"wallets": n, "labelled_1": p_, "rate": round(p_ / n, 3)} for k, (n, p_) in sorted(rows.items())}
    hub = np.array([1.0 if kind(a) == "funder nonce >= 100k" else 0.0 for a in cohort])
    out["auc_of_hub_funded_flag"] = auc(hub, y)
    out["siblings_auc_within_hub_funded"] = auc([feats[a]["siblings"] for a, h in zip(cohort, hub) if h], y[hub == 1]) if hub.sum() else None
    out["siblings_auc_within_other"] = auc([feats[a]["siblings"] for a, h in zip(cohort, hub) if not h], y[hub == 0]) if (1 - hub).sum() else None
    out["mean_fanout_degree_of_funders"] = round(float(np.mean([deg.get(f, 0) for f in funders])), 1) if deg else None

    # collectors: what are they?
    cols = d.get("collector_list", [])
    if cols:
        later = d.get("later", [])
        cn = nonces(cols)
        senders = defaultdict(set)
        for t in later:
            if t["dst"] in cols:
                senders[t["dst"]].add(t["src"])
        out["collectors"] = {
            "count": len(cols),
            "nonce_ge_100k": sum(n >= 100_000 for n in cn),
            "nonce_lt_1k": sum(n < 1000 for n in cn),
            "is_a_funder_of_the_cohort": sum(c in set(funders) for c in cols),
            "cohort_senders_each": sorted((len(senders[c]) for c in cols), reverse=True),
        }
        # labelled wallets: did they go back to the wallet that funded them?
        back = sum(1 for a in cohort if d["labels"][a] and any(t["src"] == a and t["dst"] == fund.get(a) for t in later))
        out["labelled_sent_back_to_own_funder"] = back
        # positives cluster by funder?
        pf = Counter(fund.get(a) for a in cohort if d["labels"][a])
        out["top_funder_share_of_positives"] = round(max(pf.values()) / max(1, sum(pf.values())), 3) if pf else None
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev", choices=["dev"])  # holdout is scored only by bnb_holdout.py
    a = ap.parse_args()
    res = {}
    for f in sorted(glob.glob(str(ROOT / "data" / "bnb" / a.split / "raw_*.json"))):
        d = json.loads(Path(f).read_text())
        res[str(d["block"])] = window_stats(d)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
