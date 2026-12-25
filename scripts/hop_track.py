"""Real-data check against a published sybil list: the Hop airdrop on Arbitrum.

Labels   Hop's own list of eliminated sybil wallets (1) and the wallets that kept their user airdrop (0), from
         github.com/hop-protocol/hop-airdrop (public). They are Hop's decisions, built mostly from transfers that
         connect wallets on several chains. They are not proof about any wallet.
Evidence each wallet's first MAX_OUT outgoing Arbitrum transactions, plus native ETH sent to it by plain transfer,
         1 Sep 2021 to 31 Mar 2022 (the snapshot), from the AWS public blockchain dataset. Bridge payouts are
         internal calls and do not appear.
Batches  wallets sorted by first outgoing transaction and cut every BATCH wallets. No label is used to build them.
Nothing is tuned on this data: the shipped miners run as they are. Only aggregates are written; addresses stay in
data/hop/ (gitignored).

    pip install pyarrow     # only this script needs it
    python scripts/hop_track.py            # downloads about 3 GB and keeps about 170 MB
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import json
import re
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sybil_sieve import baseline, reward  # noqa: E402
from sybil_sieve.validator_core import ValidatorCore  # noqa: E402

DATA, OUT = ROOT / "data" / "hop", ROOT / "results" / "hop"
HOP = "https://raw.githubusercontent.com/hop-protocol/hop-airdrop/9551fceaa2d0460cefe16bf9eedbbd80b2b1845b/src/data/"
S3 = "https://aws-public-blockchain.s3.us-east-2.amazonaws.com/"
DAYS = [str(dt.date(2021, 9, 1) + dt.timedelta(i)) for i in range(212)]
BATCH, MAX_OUT, SLOT_SECONDS = 500, 20, 10
MODELS = {"graph": dict(two_hop=True), "baseline": {}, "fund": dict(only="FUNDING_TREE", two_hop=True),
          "script": dict(only="SAME_SCRIPT"), "slot": dict(only="SAME_SLOT")}


def fetch(url: str) -> bytes:
    for attempt in range(4):
        try:
            return urllib.request.urlopen(url, timeout=120).read()
        except OSError:
            if attempt == 3:
                raise


def labels() -> dict[str, int]:
    DATA.mkdir(parents=True, exist_ok=True)
    for name in ("finalDistribution.csv", "eliminatedSybilAttackers.csv"):
        if not (DATA / name).exists():
            (DATA / name).write_bytes(fetch(HOP + name))
    kept = {r["address"].lower(): 0 for r in csv.DictReader(open(DATA / "finalDistribution.csv")) if int(r["hopUserTokens"]) > 0}
    return kept | {r["address"].lower(): 1 for r in csv.DictReader(open(DATA / "eliminatedSybilAttackers.csv"))}


def pull(day: str):
    out = DATA / f"tx_{day}.parquet"
    if out.exists():
        return
    who = pa.array(sorted(labels()))
    xml = fetch(f"{S3}?list-type=2&prefix=v1.1/sonarx/arbitrum/transactions/date={day}/").decode()
    parts = []
    for key in re.findall("<Key>([^<]+)", xml):
        t = pq.read_table(io.BytesIO(fetch(S3 + urllib.parse.quote(key))),
                          columns=["TIMESTAMP", "FROM_ADDRESS", "TO_ADDRESS", "VALUE", "INPUT"])
        t = t.filter(pc.fill_null(pc.or_(pc.is_in(t["FROM_ADDRESS"], who), pc.is_in(t["TO_ADDRESS"], who)), False))
        parts.append(t.set_column(4, "INPUT", pc.utf8_slice_codeunits(t["INPUT"], 0, 10)))
    if not parts:
        raise SystemExit(f"no data for {day}")
    pq.write_table(pa.concat_tables(parts), out)


def build() -> list[tuple[np.ndarray, list[str], list[dict]]]:
    lab = labels()
    outs: dict[str, list] = {}
    ins: dict[str, list] = {}
    for day in DAYS:
        t = pq.read_table(DATA / f"tx_{day}.parquet")
        rows = zip(*(t[c].to_pylist() for c in ("TIMESTAMP", "FROM_ADDRESS", "TO_ADDRESS", "VALUE", "INPUT")))
        for ts, src, dst, value, sel in sorted(rows, key=lambda r: r[0]):
            plain = sel in (None, "", "0x")
            tx = dict(slot=int(ts) // SLOT_SECONDS, src=src, dst=dst or "create", amount=float(value or 0),
                      program="system" if plain else (dst or "create"), action="transfer" if plain else sel)
            if src in lab and len(outs.setdefault(src, [])) < MAX_OUT:
                outs[src].append(tx)
            if plain and dst in lab and src != dst and value:
                ins.setdefault(dst, []).append(tx)
    order = sorted(outs, key=lambda w: (outs[w][0]["slot"], w))
    batches = []
    for i in range(0, len(order) - BATCH + 1, BATCH):
        ws = order[i:i + BATCH]
        seen = {id(t): t for w in ws for t in (*outs[w], *ins.get(w, []))}
        batches.append((np.array([lab[w] for w in ws]), ws, sorted(seen.values(), key=lambda t: t["slot"])))
    return batches


def answers(b) -> dict[str, np.ndarray]:
    y, ws, txs = b
    res = {}
    for name, kw in MODELS.items():
        p, _ = baseline.predict(ws, txs, **kw)
        res[name] = np.array([p[w] for w in ws])
    n_out = {w: 0 for w in ws}
    for t in txs:
        if t["src"] in n_out:
            n_out[t["src"]] += 1
    res["few_txs"] = np.array([1 - n_out[w] / (MAX_OUT + 1) for w in ws])   # reference: not a miner
    return res


def payout(batches, ans, clones: int, mode: str) -> dict[str, float]:
    """The validator's own scoring on these labels. The operator of `script` adds noisy clones of it."""
    core, rng, last = ValidatorCore(payout=mode), np.random.default_rng(7), []
    base = ["graph", "fund", "script", "slot"]
    hks = base + [f"clone{k}" for k in range(clones)]
    for (y, _, _), a in zip(batches, ans):
        P = np.vstack([a[m] for m in base] + [np.clip(a["script"] + rng.normal(0, 0.15, len(y)), 0, 1) for _ in range(clones)])
        ok = np.ones(len(P), bool)
        out = core._score(hks, P, ok, np.arange(len(y)), y, list(range(len(hks))))
        core._remember(hks, out, ok)
        core._apply(hks, out["reward"])
        last.append(core.weights(hks))
    w = dict(zip(hks, np.mean(last[len(last) // 2:], 0).tolist()))
    return {m: w[m] for m in base} | {"clones": sum(w[h] for h in hks[len(base):])}


def main():
    with ProcessPoolExecutor(4) as ex:
        labels()
        list(ex.map(pull, DAYS))
        batches = build()
        ans = list(ex.map(answers, batches))
    rows = {}
    for name in ans[0]:
        aucs = [reward.auc(a[name], b[0]) for a, b in zip(ans, batches)]
        rows[name] = dict(mean=float(np.mean(aucs)), low=float(np.min(aucs)), high=float(np.max(aucs)),
                          above_half=int(sum(x > 0.5 for x in aucs)),
                          skill=float(np.mean([reward.skill(a[name], b[0]) for a, b in zip(ans, batches)])))
    Y = np.concatenate([b[0] for b in batches])
    for name in MODELS:
        p = np.concatenate([a[name] for a in ans]) >= 0.5
        rows[name] |= dict(flagged_sybil=float(p[Y == 1].mean()), flagged_kept=float(p[Y == 0].mean()))
    # the subnet's combined answer: fitted on earlier batches, tested on the next one
    from sybil_sieve.contribution import _predict, fit, logit
    comb = []
    for i in range(10, len(batches)):
        X = np.vstack([np.stack([logit(ans[j][m]) for m in MODELS], 1) for j in range(max(0, i - 20), i)])
        y = np.concatenate([batches[j][0] for j in range(max(0, i - 20), i)]).astype(float)
        comb.append(reward.auc(_predict(fit(X, y), np.stack([logit(ans[i][m]) for m in MODELS], 1)), batches[i][0]))
    later = {m: float(np.mean([reward.auc(ans[i][m], batches[i][0]) for i in range(10, len(batches))])) for m in ans[0]}
    pay = {mode: {n: payout(batches, ans, n, mode) for n in (0, 3)} for mode in ("record", "contribution")}
    res = dict(batches=len(batches), wallets=len(batches) * BATCH, sybil_share=float(np.mean([b[0].mean() for b in batches])),
               txs=sum(len(b[2]) for b in batches), auc=rows, combined=dict(batches=len(comb), auc=float(np.mean(comb)),
               low=float(np.min(comb)), high=float(np.max(comb)), same_batches=later), payout=pay)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
