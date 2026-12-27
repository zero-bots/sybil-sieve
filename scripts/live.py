"""One file with everything a visitor can check about a run: network, NetUID, seed anchor, blocks, accuracy per round and the weights we sent.
Rebuilds every round first and refuses to write when a published weight does not match.

    python scripts/live.py --rounds results/localnet/rounds --log results/localnet/rounds.jsonl --network local
    python scripts/live.py --rounds logs/testnet_rounds --log logs/testnet_rounds.jsonl --network test --netuid 123 --create-tx 0x...

Run it after new rounds and push site/data/live.json: the website shows it on the "Latest rounds" page. No wallet address is in the file, only
hotkeys, which are public on chain.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from thresh.challenge import build_challenge  # noqa: E402
from thresh.reward import auc  # noqa: E402
from thresh.protocol import to_vector  # noqa: E402
from thresh.validator_core import ValidatorCore  # noqa: E402


def collect(rounds: Path, log: Path, last: int = 200) -> dict:
    rows, core, first, flagged, seen = [], None, None, Counter(), Counter()
    for f in sorted(rounds.glob("round_*.json")):
        rd = json.loads(f.read_text())
        first, core = first or rd, core or ValidatorCore(payout=rd.get("payout", "even"))
        ch = build_challenge(rd["seed"], rd["round"], batch_size=rd["batch"], difficulty=rd["difficulty"], version=rd.get("generator", 1))
        core.step(ch, rd["hotkeys"], rd["answers"], rd.get("reg_blocks"))
        w = core.weights(rd["hotkeys"])
        lead = int(np.argmax(w)) if len(w) else 0
        p = to_vector(ch.addresses, rd["answers"][lead]) if len(w) else None
        hit = None if p is None else (np.asarray(p) >= 0.5)
        farm = ch.labels == 1
        if hit is not None:
            seen.update(ch.kind)
            flagged.update(k for k, h in zip(ch.kind, hit) if h)
        rows.append(dict(round=rd["round"], block=rd["block"], wallets=len(ch.addresses), farmed=int(farm.sum()), planted=int((ch.status == 0).sum()), difficulty=rd["difficulty"], answered=sum(to_vector(ch.addresses, a) is not None for a in rd["answers"]), miners=len(rd["hotkeys"]),
                         caught=None if hit is None else round(float(hit[farm].mean()), 4), wrong=None if hit is None else round(float(hit[~farm].mean()), 4), auc=None if hit is None else round(float(auc(np.asarray(p), ch.labels)), 4)))
    if not rows:
        raise SystemExit(f"no round files in {rounds}")
    sets = [json.loads(line)["set_weights"] for line in log.read_text().splitlines() if '"set_weights"' in line]
    return dict(anchor=first.get("anchor"), generator=first.get("generator", 1), first_block=rows[0]["block"], last_block=rows[-1]["block"], total_rounds=len(rows), flagged={k: [flagged[k], n] for k, n in sorted(seen.items())}, rounds=rows[-last:],
                weights=[dict(round=s["round"], block=s["block"], ok=s["ok"], pay={h: round(w, 6) for h, w in zip(s["hotkeys"], s["weights"]) if w}) for s in sets][-20:])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rounds", type=Path, required=True)
    ap.add_argument("--log", type=Path, required=True)
    ap.add_argument("--network", choices=["local", "test", "finney"], required=True)
    ap.add_argument("--netuid", type=int)
    ap.add_argument("--create-tx", help="id or hash of the transaction that created the subnet")
    ap.add_argument("--out", type=Path, default=ROOT / "site" / "data" / "live.json")
    a = ap.parse_args()
    if a.network != "local" and a.netuid is None:
        ap.error("a public network needs --netuid")
    v = subprocess.run([sys.executable, str(ROOT / "scripts" / "verify_rounds.py"), "--rounds", str(a.rounds), "--log", str(a.log)], capture_output=True, text=True)
    if v.returncode:
        sys.exit("The rounds do not rebuild to the published weights, so nothing was written.\n" + v.stdout[-800:] + v.stderr[-800:])
    a.out.write_text(json.dumps(dict(network=a.network, netuid=a.netuid, create_tx=a.create_tx, **collect(a.rounds, a.log)), separators=(",", ":")))
    print(v.stdout.splitlines()[-1], "->", a.out)


if __name__ == "__main__":
    main()
