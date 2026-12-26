"""Labels nobody chose: which wallets that kept Hop's airdrop sent the tokens to one shared address afterwards?

The open miner scores each wallet from its Arbitrum history up to 31 March 2022, as in hop_track.py. The outcome is what the wallet did
with its HOP on Ethereum in the 30 days from 9 June 2022, when claiming opened. It uses neither Hop's sybil list nor our score.

A wallet counts as "gathered" when it sent HOP straight to an address that got HOP from 3 to 50 claiming wallets in those days. Larger
receivers are exchanges and pools. An address that passes HOP on in the same transaction, or sends it to more than 10 others, is treated
as a contract or service and left out. Sharing an address is a sign of one owner, not proof: friends can share an exchange account.

    PYTHONPATH=.:scripts python scripts/hop_after.py     # downloads about 2.6 GB, keeps about 10 MB, writes totals only
"""
import io
import json
import re
import urllib.parse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
import datetime as dt

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
from hop_track import DATA, OUT, S3, answers, build, fetch, labels

from sybil_sieve import reward

HOP = "0xc5102fe9359fd9a28f877a67e36b0f050d81a3cc"
DAYS = [str(dt.date(2022, 6, 9) + dt.timedelta(i)) for i in range(30)]
SIZES = {"3 to 50": (3, 50), "2 to 50": (2, 50), "3 to 20": (3, 20), "10 to 50": (10, 50)}
SERVICE = 10


def pull(day: str):
    out = DATA / f"hop_{day}.parquet"
    if out.exists():
        return
    keys = re.findall("<Key>([^<]+)", fetch(f"{S3}?list-type=2&prefix=v1.0/eth/token_transfers/date={day}/").decode())
    parts = []
    for key in keys:
        t = pq.read_table(io.BytesIO(fetch(S3 + urllib.parse.quote(key))), columns=["from_address", "to_address", "transaction_hash"],
                          filters=[("token_address", "=", HOP)])
        parts.append(t)
    if not parts:
        raise SystemExit(f"no data for {day}")
    pq.write_table(pa.concat_tables(parts), out)


def moves() -> list[tuple[str, str, str]]:
    t = pa.concat_tables(pq.read_table(DATA / f"hop_{d}.parquet") for d in DAYS)
    cut = lambda c: pc.binary_join_element_wise("0x", pc.utf8_slice_codeunits(t[c], -40), "").to_pylist()
    return list(zip(cut("from_address"), cut("to_address"), t["transaction_hash"].to_pylist()))


def outcome(rows, kept: set[str]):
    """Wallets that got HOP, and for each receiver the set of those wallets that paid it directly."""
    got = {b for _, b, _ in rows} & kept
    out_tx, targets, payers = defaultdict(set), defaultdict(set), defaultdict(set)
    for a, b, tx in rows:
        out_tx[a].add(tx)
        targets[a].add(b)
    for a, b, tx in rows:
        if a in got and a != b:
            payers[b].add((a, tx))
    clean = {}
    for b, sent in payers.items():
        if len(targets.get(b, ())) <= SERVICE and not any(tx in out_tx.get(b, ()) for _, tx in sent):
            clean[b] = {a for a, _ in sent}
    return got, clean


def main():
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(pull, DAYS))
    lab, rows = labels(), moves()
    got, payers = outcome(rows, {w for w, s in lab.items() if s == 0})
    batches = build()
    with ProcessPoolExecutor(4) as ex:
        ans = list(ex.map(answers, batches))
    ws = [w for b in batches for w in b[1]]
    keep = np.array([w in got for w in ws])
    P = {m: np.concatenate([a[m] for a in ans])[keep] for m in ("graph", "few_txs")}
    mine, rng = [w for w in ws if w in got], np.random.default_rng(1)
    res = dict(days=len(DAYS), kept_wallets_that_got_hop=len(mine), rules={})
    for name, (lo, hi) in SIZES.items():
        shared = {a for s in payers.values() if lo <= len(s) <= hi for a in s}
        y = np.array([w in shared for w in mine], int)
        boot = []
        for _ in range(300):
            i = rng.integers(0, len(y), len(y))
            boot.append(reward.auc(P["graph"][i], y[i]))
        bands = [("under 0.3", 0, .3), ("0.3 to 0.5", .3, .5), ("0.5 to 0.7", .5, .7), ("0.7 to 0.9", .7, .9), ("0.9 and up", .9, 1.01)]
        res["rules"][name] = dict(gathered=int(y.sum()), share=float(y.mean()), auc=reward.auc(P["graph"], y), auc_interval=np.quantile(boot, (.025, .975)).tolist(), count_only=reward.auc(P["few_txs"], y),
                                  bands=[dict(score=n, wallets=int(m.sum()), gathered=float(y[m].mean()) if m.any() else None) for n, a, b in bands for m in [(P["graph"] >= a) & (P["graph"] < b)]])
    (OUT / "after.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
