"""A second real-data check, a year later and with another team's list: LayerZero's airdrop, seen from Arbitrum.

The design below was written down before any score was computed, and nothing is tuned on this data.

Labels   1 = on the first sybil list LayerZero published in May 2024 (found by LayerZero, Chaos Labs and Nansen, or self-reported). The original
         repository is gone, so we read a public copy of the file. 0 = not on that list, and claimed the ZRO token on Arbitrum on
         20, 21 or 22 June 2024. Later reports removed more wallets, and a farmer who was never caught counts as honest here.
Evidence each wallet's first 20 outgoing Arbitrum transactions in April 2023, plus native ETH sent to it by plain transfer that month. That is
         more than a year before the list. Wallets with no outgoing transaction that month are left out.
Batches  wallets sorted by first outgoing transaction of the month, cut every 500, and 60 batches spread evenly over the month.
Only totals are written. Addresses stay in data/l0/ (gitignored).

    PYTHONPATH=.:scripts python scripts/l0_track.py       # downloads about 15 GB, keeps about 1 GB
"""
import csv
import datetime as dt
import io
import json
import re
import urllib.parse
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
from hop_track import MAX_OUT, MODELS, ROOT, S3, SLOT_SECONDS, answers, fetch

from sybil_sieve import reward

DATA, OUT = ROOT / "data" / "l0", ROOT / "results" / "l0"
LIST = "https://raw.githubusercontent.com/psrvere/layerzero-sybil-checker/main/initialList.csv"
CLAIM, CALL = "0xb09f16f625b363875e39ada56c03682088471523", "0xac6ae3ee"
CLAIM_DAYS, DAYS = ["2024-06-20", "2024-06-21", "2024-06-22"], [str(dt.date(2023, 4, 1) + dt.timedelta(i)) for i in range(30)]
BATCH, BATCHES = 500, 60


def keys(day: str) -> list[str]:
    found = re.findall("<Key>([^<]+)", fetch(f"{S3}?list-type=2&prefix=v1.1/sonarx/arbitrum/transactions/date={day}/").decode())
    if not found:
        raise SystemExit(f"no data for {day}")
    return found


def claimed(key: str) -> set[str]:
    t = pq.read_table(io.BytesIO(fetch(S3 + urllib.parse.quote(key))), columns=["FROM_ADDRESS", "TO_ADDRESS", "INPUT"])
    t = t.filter(pc.equal(t["TO_ADDRESS"], CLAIM))
    return set(t.filter(pc.starts_with(t["INPUT"], CALL))["FROM_ADDRESS"].to_pylist())


def labels(ex) -> dict[str, int]:
    DATA.mkdir(parents=True, exist_ok=True)
    raw, done = DATA / "initialList.csv", DATA / "claimed.txt"
    if not raw.exists():
        raw.write_bytes(fetch(LIST))
    if not done.exists():
        done.write_text("\n".join(sorted(set().union(*ex.map(claimed, [k for d in CLAIM_DAYS for k in keys(d)])))))
    listed = {r["ADDRESS"].strip().lower() for r in csv.DictReader(raw.open())}
    return {w: 0 for w in done.read_text().split()} | {w: 1 for w in listed}


WHO = None


def ready():
    global WHO
    listed = {r["ADDRESS"].strip().lower() for r in csv.DictReader((DATA / "initialList.csv").open())}
    WHO = pa.array(sorted(listed | set((DATA / "claimed.txt").read_text().split())))


def pull(key: str):
    out = DATA / (re.sub(r"\W+", "_", key.split("transactions/")[1]) + ".parquet")
    if out.exists():
        return
    t = pq.read_table(io.BytesIO(fetch(S3 + urllib.parse.quote(key))), columns=["TIMESTAMP", "FROM_ADDRESS", "TO_ADDRESS", "VALUE", "INPUT"])
    t = t.set_column(4, "INPUT", pc.utf8_slice_codeunits(t["INPUT"], 0, 10))
    plain = pc.fill_null(pc.or_(pc.equal(t["INPUT"], ""), pc.equal(t["INPUT"], "0x")), True)
    t = t.filter(pc.fill_null(pc.or_(pc.is_in(t["FROM_ADDRESS"], WHO), pc.and_(plain, pc.is_in(t["TO_ADDRESS"], WHO))), False))
    pq.write_table(t, out)


def build(lab: dict[str, int]):
    t = pa.concat_tables(pq.read_table(f) for f in sorted(DATA.glob("*.parquet")))
    known = pa.array(list(lab))
    sent = t.filter(pc.is_in(t["FROM_ADDRESS"], known))
    first = sent.group_by("FROM_ADDRESS").aggregate([("TIMESTAMP", "min")])
    order = [w for _, w in sorted(zip(first["TIMESTAMP_min"].to_pylist(), first["FROM_ADDRESS"].to_pylist()))]
    cuts = [order[i:i + BATCH] for i in range(0, len(order) - BATCH + 1, BATCH)]
    cuts = [cuts[int(k)] for k in np.linspace(0, len(cuts) - 1, BATCHES)]
    mine = pa.array([w for c in cuts for w in c])
    t = t.filter(pc.fill_null(pc.or_(pc.is_in(t["FROM_ADDRESS"], mine), pc.is_in(t["TO_ADDRESS"], mine)), False)).sort_by("TIMESTAMP")
    chosen, outs, ins = set(mine.to_pylist()), {}, {}
    for ts, src, dst, value, sel in zip(*(t[c].to_pylist() for c in ("TIMESTAMP", "FROM_ADDRESS", "TO_ADDRESS", "VALUE", "INPUT"))):
        plain = sel in (None, "", "0x")
        tx = dict(slot=int(ts) // SLOT_SECONDS, src=src, dst=dst or "create", amount=float(value or 0), program="system" if plain else (dst or "create"), action="transfer" if plain else sel)
        if src in chosen and len(outs.setdefault(src, [])) < MAX_OUT:
            outs[src].append(tx)
        if plain and dst in chosen and src != dst and value:
            ins.setdefault(dst, []).append(tx)
    batches = []
    for ws in cuts:
        seen = {id(x): x for w in ws for x in (*outs[w], *ins.get(w, []))}
        batches.append((np.array([lab[w] for w in ws]), ws, sorted(seen.values(), key=lambda x: x["slot"])))
    return batches, len(order)


def main():
    with ProcessPoolExecutor(4) as ex:
        lab = labels(ex)
    with ProcessPoolExecutor(3, initializer=ready) as ex:
        list(ex.map(pull, [k for d in DAYS for k in keys(d)]))
    batches, active = build(lab)
    with ProcessPoolExecutor(4) as ex:
        ans = list(ex.map(answers, batches))
    Y, rng, rows = np.concatenate([b[0] for b in batches]), np.random.default_rng(1), {}
    for m in ans[0]:
        a = np.array([reward.auc(x[m], b[0]) for x, b in zip(ans, batches)])
        boot = a[rng.integers(0, len(a), (5000, len(a)))].mean(1)
        rows[m] = dict(mean=float(a.mean()), interval=np.quantile(boot, (.025, .975)).tolist(), low=float(a.min()), high=float(a.max()))
        if m in MODELS:
            p = np.concatenate([x[m] for x in ans]) >= 0.5
            rows[m] |= dict(flagged_listed=float(p[Y == 1].mean()), flagged_claimed=float(p[Y == 0].mean()))
    res = dict(listed=sum(lab.values()), claimed_not_listed=len(lab) - sum(lab.values()), active_in_april=active, batches=len(batches), wallets=len(Y), listed_share=float(Y.mean()), txs=sum(len(b[2]) for b in batches), auc=rows)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
