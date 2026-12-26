"""Score the wallets in a transaction export with the open graph miner. Same reading and same scores as the website.

    python -m sybil_sieve.scan transfers.csv --out scores.csv
    python -m sybil_sieve.scan transfers.csv more.csv --wallets claimers.txt --exchange 0xabc... --threshold 0.7
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import re
import sys
from pathlib import Path

from sybil_sieve import baseline

FIELDS = {
    "src": r"(from|sender|source|from[_ ]?address|src)", "dst": r"(to|recipient|receiver|destination|to[_ ]?address|dst)",
    "time": r"(unix ?timestamp|unixtimestamp|timestamp|block[_ ]?timestamp|block[_ ]?time|date ?time ?\(utc\)|datetime|date|time)",
    "amount": r"(value|amount|quantity|value[_ ]?in.*|value ?\(.*\)|amount ?\(.*\)|value[_ ]?eth)", "out": r"value[_ ]?out.*",
    "method": r"(method|method ?id|function|action|method[_ ]?name|input|selector)",
}
PLAIN = {"", "0x", "transfer", "native transfer", "transfer*"}
SLOT_SECONDS = 10


def norm(address: str) -> str:
    """Hex addresses ignore case. Solana, Tron and Bitcoin addresses do not."""
    return address.lower() if address[:2].lower() == "0x" else address


def when(text: str) -> float | None:
    if re.fullmatch(r"\d+(\.\d+)?", text):
        n = float(text)
        return n / 1000 if n > 1e11 else n
    try:
        t = dt.datetime.fromisoformat(text.replace(" UTC", ""))
    except ValueError:
        return None
    return (t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)).timestamp()


def number(text: str) -> float:
    m = re.match(r"-?\d*\.?\d+(e[+-]?\d+)?", text.replace(",", ""), re.I)
    return float(m.group(0)) if m else 0.0


def read(text: str) -> tuple[list[dict], int]:
    """Transactions in a CSV or TSV export, and the number of rows that could not be read."""
    text = text.lstrip("\ufeff")
    head = text.split("\n", 1)[0]
    rows = [[c.strip() for c in r] for r in csv.reader(io.StringIO(text), delimiter=max(",;\t", key=head.count))]
    rows = [r for r in rows if any(r)]
    if len(rows) < 2:
        raise ValueError("The file has no transactions. It needs a header row and at least one row below it.")
    col = {f: next((i for i, h in enumerate(rows[0]) if re.fullmatch(p, h, re.I)), None) for f, p in FIELDS.items()}
    lost = [name for f, name in (("src", "from"), ("dst", "to"), ("time", "timestamp")) if col[f] is None]
    if lost:
        raise ValueError(f"Column not found: {', '.join(lost)}. Rename the right column and try again.")
    txs, skipped = [], 0
    for r in rows[1:]:
        cell = lambda f: r[col[f]] if col[f] is not None and col[f] < len(r) else ""
        src, dst, time = norm(cell("src")), norm(cell("dst")), when(cell("time"))
        if not src or not dst or time is None:
            skipped += 1
            continue
        method = cell("method").lower()
        method = method[:10] if method.startswith("0x") else method
        txs.append(dict(time=time, src=src, dst=dst, amount=number(cell("amount")) or number(cell("out")), method=method))
    return txs, skipped


def scan(txs: list[dict], wallets: list[str] | None = None, exchanges: set[str] = frozenset()) -> list[dict]:
    """Highest score first. Without a list it scores wallets that used an app: pure payers and contracts are not claimants."""
    mapped = []
    for t in txs:
        plain = t["method"] in PLAIN
        if plain and t["src"] in exchanges:
            continue
        mapped.append(dict(slot=int(t["time"] // SLOT_SECONDS), src=t["src"], dst=t["dst"], amount=t["amount"],
                           program="system" if plain else t["dst"], action="transfer" if plain else t["method"]))
    mapped.sort(key=lambda t: t["slot"])
    ws = list(dict.fromkeys(map(norm, wallets) if wallets else (t["src"] for t in mapped if t["program"] != "system")))
    p, why = baseline.predict(ws, mapped, two_hop=True)
    return sorted((dict(wallet=w, score=p[w], clue=why[w]) for w in ws), key=lambda r: -r["score"])


def verdict(score: float, threshold: float = 0.5) -> str:
    return "suspect" if score >= threshold else "review" if score >= threshold - 0.2 else "fine"


def report(texts: list[str], wallets: list[str] | None = None, exchanges=(), threshold: float = 0.5) -> dict:
    """Scores one or more exports given as text. A transaction in two exports counts once."""
    seen: dict[tuple, int] = {}
    txs, skipped = [], 0
    for text in texts:
        here: dict[tuple, int] = {}
        got, bad = read(text)
        skipped += bad
        for t in got:
            k = tuple(t.values())
            here[k] = here.get(k, 0) + 1
            if here[k] > seen.get(k, 0):
                seen[k] = here[k]
                txs.append(t)
    rows = [dict(r, verdict=verdict(r["score"], threshold)) for r in scan(txs, wallets, {norm(x) for x in exchanges})]
    count = {v: sum(r["verdict"] == v for r in rows) for v in ("suspect", "review", "fine")}
    return dict(transactions=len(txs), skipped_rows=skipped, wallets=len(rows), threshold=threshold, counts=count, results=rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m sybil_sieve.scan", description="Score the wallets in a transaction export.")
    ap.add_argument("files", nargs="+", type=Path, help="CSV or TSV exports with from, to and timestamp columns")
    ap.add_argument("--wallets", type=Path, help="only score these wallets, one per line")
    ap.add_argument("--exchange", nargs="*", default=[], help="payers that are an exchange or bridge, not a shared owner")
    ap.add_argument("--threshold", type=float, default=0.5, help="suspect from this score (default 0.5)")
    ap.add_argument("--fail-over", type=float, metavar="SHARE", help="exit with code 1 when more than this share is suspect, for example 0.3")
    ap.add_argument("--out", type=Path, help="write every wallet to this CSV")
    a = ap.parse_args(argv)
    try:
        only = a.wallets.read_text().split() if a.wallets else None
        rep = report([f.read_text() for f in a.files], only, a.exchange, a.threshold)
    except (OSError, ValueError) as e:
        print(e, file=sys.stderr)
        return 2
    res, n = rep["results"], rep["counts"]
    print(f"{rep['transactions']} transactions, {len(res)} wallets: {n['suspect']} suspect, {n['review']} to review, {n['fine']} fine")
    if a.out:
        with a.out.open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["wallet", "score", "verdict", "main_clue"])
            w.writerows([r["wallet"], r["score"], r["verdict"], r["clue"]] for r in res)
    else:
        for r in res[:20]:
            print(f"{r['score']:.2f}  {r['verdict']:8}{r['clue']:15}{r['wallet']}")
        if len(res) > 20:
            print(f"... and {len(res) - 20} more. Use --out to save them all.")
    if a.fail_over is not None and res and n["suspect"] / len(res) > a.fail_over:
        print(f"More than {a.fail_over:.0%} of the wallets are suspect.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
