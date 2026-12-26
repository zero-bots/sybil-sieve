"""Follow a list in the weeks before the snapshot. Run it once a day with a fresh export; it tells you what changed since last time.

    python -m sybil_sieve.watch campaign.json today.csv --exchange 0xabc...
    python -m sybil_sieve.watch campaign.json today.csv --webhook https://...      # sends totals only, never an address

campaign.json holds the last verdict of every wallet and one line of totals per run. It contains your wallet list: keep it private.
Exit code 1 means something needs a look, so a cron job can send you a mail.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from collections import defaultdict
from pathlib import Path

from sybil_sieve import scan
from sybil_sieve.api import notify

WAVE = 20   # this many new wallets with the same first payer is a wave


def waves(txs: list[dict], new: set[str], exchanges: set[str], size: int) -> list[dict]:
    first: dict[str, str] = {}
    for t in sorted(txs, key=lambda t: t["time"]):
        if t["method"] in scan.PLAIN and t["dst"] in new:
            first.setdefault(t["dst"], t["src"])
    by = defaultdict(list)
    for w, payer in first.items():
        if payer not in exchanges:
            by[payer].append(w)
    return sorted((dict(payer=p, wallets=len(ws)) for p, ws in by.items() if len(ws) >= size), key=lambda g: -g["wallets"])


def step(state: dict, texts: list[str], wallets=None, exchanges=(), threshold: float = 0.5, wave: int = WAVE, day: str | None = None) -> tuple[dict, dict]:
    """Returns the new state and what changed. The first run only records the list."""
    ex = {scan.norm(x) for x in exchanges}
    rep = scan.report(texts, wallets, ex, threshold)
    now, old = {r["wallet"]: r["verdict"] for r in rep["results"]}, state.get("wallets", {})
    new = set(now) - set(old) if old else set()
    txs = [t for x in texts for t in scan.read(x)[0]]
    diff = dict(day=day or dt.datetime.now(dt.timezone.utc).date().isoformat(), first_run=not old, wallets=len(now), suspect=rep["counts"]["suspect"], new_wallets=len(new),
                new_suspects=sum(now[w] == "suspect" and old.get(w) != "suspect" for w in now) if old else 0, cleared=sum(old[w] == "suspect" and now.get(w, "fine") != "suspect" for w in old),
                waves=waves(txs, new, ex, wave))
    log = [*state.get("log", []), {k: (len(v) if k == "waves" else v) for k, v in diff.items()}]
    return dict(wallets=now, log=log), diff


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m sybil_sieve.watch", description="Compare today's list with the last run.")
    ap.add_argument("state", type=Path)
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--wallets", type=Path)
    ap.add_argument("--exchange", nargs="*", default=[])
    ap.add_argument("--threshold", type=float, default=0.5)
    ap.add_argument("--wave", type=int, default=WAVE, help=f"new wallets with one payer that count as a wave (default {WAVE})")
    ap.add_argument("--webhook")
    a = ap.parse_args(argv)
    try:
        state = json.loads(a.state.read_text()) if a.state.exists() else {}
        state, d = step(state, [f.read_text() for f in a.files], a.wallets.read_text().split() if a.wallets else None, a.exchange, a.threshold, a.wave)
    except (OSError, ValueError) as e:
        print(e, file=sys.stderr)
        return 2
    tmp = a.state.with_suffix(".tmp")
    tmp.write_text(json.dumps(state))
    tmp.replace(a.state)      # a crash halfway must not lose the history
    print(f"{d['day']}: {d['wallets']:,} wallets, {d['suspect']:,} suspect" + (". First run, nothing to compare with yet." if d["first_run"] else f", {d['new_wallets']:,} new, {d['new_suspects']:,} newly suspect, {d['cleared']:,} no longer suspect"))
    for g in d["waves"][:10]:
        print(f"  wave: {g['wallets']:,} new wallets were first paid by {g['payer']}")
    if a.webhook:
        notify(a.webhook, state["log"][-1], "list.checked")
    return int(bool(d["waves"] or d["new_suspects"]))


if __name__ == "__main__":
    raise SystemExit(main())
