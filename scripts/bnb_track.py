"""BNB Chain data track: a real-wallet challenge built only from public RPC reads, labelled by what the
wallets did LATER.

1. Cohort: in a short window of USDT (BEP-20) transfers, find one-to-many senders (fan-outs to >= FANOUT
   distinct recipients). Their recipients that are plain accounts (no contract code) and not busy form the cohort.
2. Evidence (what a miner sees): every USDT transfer touching the cohort from LOOKBACK blocks before the window
   to its end, in the subnet's Tx format (slot = block number).
3. Label (what the validator holds back): over the next HORIZON blocks, a cohort wallet is labelled 1 when it
   sends USDT to a "collector": a plain account that receives from >= FANIN distinct cohort wallets. That is
   the sweep pattern of a farm. Label 0 otherwise. It is a pattern in later behaviour, not a claim about who
   owns a wallet.

Only aggregate numbers are published (results/bnb/summary_*.json). The raw pull and the pseudonymised challenge
(addresses replaced by a keyed hash, key never saved) stay local in data/bnb/ (gitignored): exact amounts and
block numbers would let anyone match a pseudonym back to a real address.

    python scripts/bnb_track.py [--block N] [--out results/bnb]
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import secrets
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sybil_sieve import reward  # noqa: E402
from sybil_sieve.strategies import STRATEGIES  # noqa: E402

RPC = os.environ.get("BSC_RPC", "https://bsc-rpc.publicnode.com")
USDT = "0x55d398326f99059fF775485246999027B3197955"
TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
# shortcut: the free public RPC serves only ~10k blocks of logs; with an archive RPC (BSC_RPC=...) raise HORIZON
WINDOW, LOOKBACK, HORIZON, CHUNK = 120, 1500, 7500, 3000
FANOUT, FANIN, BUSY, MAX_COHORT = 8, 5, 6, 600


def rpc(method, params, tries=5):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    for k in range(tries):
        try:
            req = urllib.request.Request(RPC, body, {"content-type": "application/json", "user-agent": "sybil-sieve-research"})
            d = json.load(urllib.request.urlopen(req, timeout=90))
            if "result" in d:
                return d["result"]
            err = d.get("error")
        except urllib.error.HTTPError as e:  # 403 / 429: keep the server's reason, back off
            err = f"{e.code} {e.read()[:200]!r}"
        except OSError as e:
            err = str(e)
        time.sleep(2 * (k + 1))
    raise RuntimeError(f"{method} failed: {err}")


def logs(frm, to, topics):
    out, b = [], frm
    while b <= to:
        e = min(to, b + CHUNK - 1)
        out += _logs(b, e, topics)
        b = e + 1
        time.sleep(0.3)
    return out


def _logs(b, e, topics):
    try:
        return rpc("eth_getLogs", [{"fromBlock": hex(b), "toBlock": hex(e), "address": USDT, "topics": topics}], tries=2)
    except RuntimeError as err:
        if "max results" not in str(err) or b == e:
            raise
        m = (b + e) // 2  # too many logs in one reply: split the range
        return _logs(b, m, topics) + _logs(m + 1, e, topics)


def tx(l):
    return dict(slot=int(l["blockNumber"], 16), src="0x" + l["topics"][1][-40:], dst="0x" + l["topics"][2][-40:],
                amount=int(l["data"], 16) / 1e18, program="usdt", action="transfer")


_code: dict[str, bool] = {}


def eoas(addrs):
    """Plain accounts among addrs (no contract code), 20 eth_getCode calls per batch request."""
    todo = [a for a in addrs if a not in _code]
    for i in range(0, len(todo), 20):
        part = todo[i:i + 20]
        body = json.dumps([{"jsonrpc": "2.0", "id": k, "method": "eth_getCode", "params": [a, "latest"]} for k, a in enumerate(part)]).encode()
        req = urllib.request.Request(RPC, body, {"content-type": "application/json", "user-agent": "sybil-sieve-research"})
        for k in range(6):
            try:
                rows = json.load(urllib.request.urlopen(req, timeout=90))
                break
            except urllib.error.HTTPError as e:  # 429: back off and retry
                if e.code != 429 or k == 5:
                    raise
                time.sleep(2 * (k + 1))
        for r in rows:
            _code[part[r["id"]]] = r.get("result") in ("0x", "0x0")
        time.sleep(0.4)
    return [a for a in addrs if _code.get(a)]


def pad(a):
    return "0x" + "0" * 24 + a[2:].lower()


def by_wallets(frm, to, wallets, field):
    """USDT transfers where `field` (1 = sender, 2 = recipient) is one of `wallets`, 40 wallets per request."""
    out = []
    for i in range(0, len(wallets), 40):
        topics = [TRANSFER, [pad(w) for w in wallets[i:i + 40]]] if field == 1 else [TRANSFER, None, [pad(w) for w in wallets[i:i + 40]]]
        out += logs(frm, to, topics)
    return out


def build(block: int):
    w0, w1 = block - WINDOW, block
    win = [tx(l) for l in logs(w0, w1, [TRANSFER]) if len(l["topics"]) >= 3]
    recips, activity = defaultdict(set), defaultdict(int)
    for t in win:
        recips[t["src"]].add(t["dst"])
        activity[t["src"]] += 1
        activity[t["dst"]] += 1
    fanouts = [s for s, r in recips.items() if len(r) >= FANOUT]
    cand = sorted({d for s in fanouts for d in recips[s] if activity[d] <= BUSY})
    cohort = eoas(cand[: MAX_COHORT * 2])[:MAX_COHORT]
    cs = set(cohort)
    ev = {(t["slot"], t["src"], t["dst"], t["amount"]): t for t in win if t["src"] in cs or t["dst"] in cs}
    for l in by_wallets(w0 - LOOKBACK, w0 - 1, cohort, 2) + by_wallets(w0 - LOOKBACK, w0 - 1, cohort, 1):
        t = tx(l)
        ev[(t["slot"], t["src"], t["dst"], t["amount"])] = t
    evidence = sorted(ev.values(), key=lambda t: t["slot"])
    later = [tx(l) for l in by_wallets(w1 + 1, w1 + HORIZON, cohort, 1)]
    senders = defaultdict(set)
    for t in later:
        senders[t["dst"]].add(t["src"])
    collectors = set(eoas([c for c, s in senders.items() if len(s) >= FANIN]))
    labels = {a: int(any(t["src"] == a and t["dst"] in collectors for t in later)) for a in cohort}
    return dict(block=block, window=[w0, w1], horizon=[w1 + 1, w1 + HORIZON], fanouts=len(fanouts),
                fanout_degree={f: len(recips[f]) for f in fanouts}, collector_list=sorted(collectors), later=later,
                cohort=cohort, evidence=evidence, labels=labels, collectors=len(collectors), later_txs=len(later))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--block", type=int, default=None, help="window end; default = head - HORIZON - 20")
    ap.add_argument("--out", default=str(ROOT / "results" / "bnb"))
    ap.add_argument("--holdout", action="store_true", help="save the raw pull to data/bnb/holdout only; no scoring")
    a = ap.parse_args()
    head = int(rpc("eth_blockNumber", []), 16)
    block = a.block or head - HORIZON - 20
    d = build(block)
    raw = ROOT / "data" / "bnb" / ("holdout" if a.holdout else "dev")
    raw.mkdir(parents=True, exist_ok=True)
    (raw / f"raw_{block}.json").write_text(json.dumps(d))  # real addresses: local only
    if a.holdout:  # kept blind until the final one-time scoring
        print("holdout saved", block, len(d["cohort"]))
        return

    key = secrets.token_bytes(32)  # never published: pseudonyms can't be reversed by hashing chain addresses
    H = lambda x: "w" + hmac.new(key, x.lower().encode(), hashlib.sha256).hexdigest()[:16]  # noqa: E731
    addrs = [H(x) for x in d["cohort"]]
    txs = [dict(t, src=H(t["src"]), dst=H(t["dst"])) for t in d["evidence"]]
    y = np.array([d["labels"][x] for x in d["cohort"]], float)
    scores = {}
    for name in ("graph", "baseline", "slot_only", "random"):
        p, _ = STRATEGIES[name](addrs, txs)
        v = np.array([p[x] for x in addrs])
        scores[name] = dict(auc=round(reward.auc(v, y), 3), skill=round(reward.skill(v, y), 3))
    summary = dict(chain="BNB Smart Chain", token="USDT (BEP-20)", rpc_reads_only=True, window_blocks=d["window"],
                   horizon_blocks=d["horizon"], fanout_senders=d["fanouts"], cohort=len(addrs),
                   evidence_txs=len(txs), later_txs=d["later_txs"], collectors=d["collectors"],
                   labelled_sweep=int(y.sum()), labelled_no_sweep=int(len(y) - y.sum()), miners=scores,
                   rule=f"label 1 = within {HORIZON} blocks sent USDT to a plain account that received from >= {FANIN} cohort wallets")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    # pseudonymised challenge stays local too: exact amounts + block numbers could be matched back to real addresses
    (raw / f"challenge_{block}.json").write_text(json.dumps(dict(summary=summary, addresses=addrs, txs=txs, labels=y.astype(int).tolist())))
    (out / f"summary_{block}.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
