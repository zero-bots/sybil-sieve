"""No export at hand? Give a claim contract and dates, and get two files for the scanner: who called it, and what those wallets did before.

    python scripts/claimants.py 0xb09f16f625b363875e39ada56c03682088471523 --chain arbitrum --claim 2024-06-20 --history 2024-06-01 2024-06-07 --out zro

Writes zro_wallets.txt and zro_transactions.csv. Reads the AWS public blockchain dataset (Arbitrum and Base), which needs no account. A day of
Arbitrum is 0.3 to 2 GB to download, so start with a few days. Wallets that called through another contract are not found.
"""
import argparse
import csv
import datetime as dt
import io
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

S3 = "https://aws-public-blockchain.s3.us-east-2.amazonaws.com/"
COLS = ["TIMESTAMP", "FROM_ADDRESS", "TO_ADDRESS", "VALUE", "INPUT"]


def get(url: str) -> bytes:
    for attempt in range(4):
        try:
            return urllib.request.urlopen(url, timeout=180).read()
        except OSError:
            if attempt == 3:
                raise


def day(chain: str, date: str, keep) -> pa.Table:
    keys = re.findall("<Key>([^<]+)", get(f"{S3}?list-type=2&prefix=v1.1/sonarx/{chain}/transactions/date={date}/").decode())
    if not keys:
        sys.exit(f"No {chain} data for {date}.")
    with ThreadPoolExecutor(3) as ex:
        return pa.concat_tables(ex.map(lambda k: keep(pq.read_table(io.BytesIO(get(S3 + urllib.parse.quote(k))), columns=COLS)), keys))


def rows(t: pa.Table):
    """Scanner columns. The method is the first 4 bytes of the call, or empty for a plain payment."""
    for ts, src, dst, value, data in sorted(zip(*(t[c].to_pylist() for c in COLS)), key=lambda r: r[0]):
        yield [int(ts), src, dst or "create", value or 0, "" if data in (None, "", "0x") else data[:10]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("contract")
    ap.add_argument("--chain", choices=["arbitrum", "base"], default="arbitrum")
    ap.add_argument("--claim", nargs="+", required=True, help="days on which people claimed")
    ap.add_argument("--history", nargs=2, required=True, metavar=("FIRST", "LAST"), help="days whose transactions to collect")
    ap.add_argument("--out", default="claimants")
    a = ap.parse_args()
    contract = a.contract.lower()
    if not re.fullmatch(r"0x[0-9a-f]{40}", contract):
        ap.error("write the contract as 0x and 40 characters")
    try:
        first, last = map(dt.date.fromisoformat, a.history)
        [dt.date.fromisoformat(d) for d in a.claim]
    except ValueError:
        ap.error("write days as 2024-06-20")
    who = sorted({w for d in a.claim for w in day(a.chain, d, lambda t: t.filter(pc.equal(t["TO_ADDRESS"], contract)))["FROM_ADDRESS"].to_pylist()})
    if not who:
        sys.exit("Nobody called this contract on those days.")
    open(f"{a.out}_wallets.txt", "w").write("\n".join(who) + "\n")
    print(f"{len(who):,} wallets called it", flush=True)
    known, n = pa.array(who), 0
    with open(f"{a.out}_transactions.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["timestamp", "from", "to", "value", "method"])
        for i in range((last - first).days + 1):
            t = day(a.chain, str(first + dt.timedelta(i)), lambda t: t.filter(pc.fill_null(pc.or_(pc.is_in(t["FROM_ADDRESS"], known), pc.is_in(t["TO_ADDRESS"], known)), False)))
            for r in rows(t):
                w.writerow(r)
                n += 1
    print(f"{n:,} transactions. Next: python -m sybil_sieve.scan {a.out}_transactions.csv --wallets {a.out}_wallets.txt --out scores.csv")


if __name__ == "__main__":
    main()
