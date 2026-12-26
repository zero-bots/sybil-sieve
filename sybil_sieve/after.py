"""What did the wallets do after the airdrop? The outcome arrives weeks later and nobody chose it, so it can check a decision.

    python -m sybil_sieve.after token_transfers.csv --scores scores.csv --start 2022-06-09 --days 30 --out later.csv

token_transfers.csv is an export of the airdropped token's transfers. scores.csv is what `sybil_sieve.scan --out` wrote before the airdrop.
"moved" = sent any of the token within the window. "gathered" = sent it to an address that also got it from 2 to 49 other wallets on the
list. Larger receivers are treated as exchanges and pools. Friends can share an exchange account, so gathering is a sign, not proof.
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path

from sybil_sieve import scan

MIN_SHARED, MAX_SHARED = 3, 50


def outcome(txs: list[dict], wallets: list[str], start: float, days: float) -> dict[str, dict]:
    listed, end = {scan.norm(w) for w in wallets}, start + days * 86400
    first: dict[str, float] = {}
    paid_by: dict[str, set] = defaultdict(set)
    for t in txs:
        if start <= t["time"] < end and t["src"] in listed and t["src"] != t["dst"]:
            first[t["src"]] = min(t["time"], first.get(t["src"], t["time"]))
            paid_by[t["dst"]].add(t["src"])
    shared = {w: len(ws) for ws in sorted(paid_by.values(), key=len) if MIN_SHARED <= len(ws) <= MAX_SHARED for w in ws}
    return {w: dict(moved=w in first, days=round((first[w] - start) / 86400, 1) if w in first else None, gathered=w in shared, with_others=shared.get(w, 1) - 1) for w in listed}


def compare(verdicts: dict[str, str], res: dict[str, dict]) -> list[dict]:
    rows = []
    for v in ("suspect", "review", "fine"):
        ws = [w for w, x in verdicts.items() if x == v and w in res]
        n = max(1, len(ws))
        rows.append(dict(verdict=v, wallets=len(ws), moved=sum(res[w]["moved"] for w in ws) / n, gathered=sum(res[w]["gathered"] for w in ws) / n))
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m sybil_sieve.after", description="Compare a decision with what the wallets did later.")
    ap.add_argument("files", nargs="+", type=Path, help="exports of the token's transfers")
    ap.add_argument("--scores", type=Path, required=True, help="CSV written by sybil_sieve.scan --out")
    ap.add_argument("--start", required=True, help="when claiming opened, for example 2022-06-09")
    ap.add_argument("--days", type=float, default=30)
    ap.add_argument("--out", type=Path, help="write the later label of every wallet")
    a = ap.parse_args(argv)
    try:
        start = scan.when(a.start)
        if start is None:
            raise ValueError("Write --start as a date, for example 2022-06-09.")
        with a.scores.open(newline="") as f:
            verdicts = {scan.norm(r["wallet"]): r["verdict"] for r in csv.DictReader(f)}
        txs = [t for p in a.files for t in scan.read(p.read_text())[0]]
    except KeyError:
        print("The scores file needs the columns wallet and verdict.", file=sys.stderr)
        return 2
    except (OSError, ValueError) as e:
        print(e, file=sys.stderr)
        return 2
    res = outcome(txs, list(verdicts), start, a.days)
    print(f"{'verdict':<10}{'wallets':>9}{'moved':>9}{'gathered':>10}")
    for r in compare(verdicts, res):
        print(f"{r['verdict']:<10}{r['wallets']:>9,}{r['moved']:>9.1%}{r['gathered']:>10.1%}")
    if a.out:
        with a.out.open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["wallet", "verdict_before", "moved", "days_until_moved", "gathered", "gathered_with"])
            w.writerows([k, verdicts[k], v["moved"], "" if v["days"] is None else v["days"], v["gathered"], v["with_others"]] for k, v in res.items())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
