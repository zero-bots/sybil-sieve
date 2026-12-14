"""Sybil Sieve validator (bittensor v11).

Every round: build a fresh challenge (planted + delayed + filler wallets), query every miner
that published an endpoint over signed HTTP, score with ValidatorCore, and every few rounds
push weights with the SetWeights intent (commit-reveal handled by the SDK).

    python neurons/validator.py --netuid <N> --network test --wallet.name sybil-validator --wallet.hotkey default
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import secrets
import sys
from pathlib import Path

import bittensor as bt
from bittensor.wallet import Wallet

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sybil_sieve import transport  # noqa: E402
from sybil_sieve.challenge import build_challenge  # noqa: E402
from sybil_sieve.protocol import LabelRequest  # noqa: E402
from sybil_sieve.validator_core import ValidatorCore  # noqa: E402

log = logging.getLogger("validator")


def parse():
    ap = argparse.ArgumentParser()
    ap.add_argument("--netuid", type=int, required=True)
    ap.add_argument("--network", default="test")
    ap.add_argument("--wallet.name", dest="wallet_name", default="sybil-validator")
    ap.add_argument("--wallet.hotkey", dest="wallet_hotkey", default="default")
    ap.add_argument("--wallet.path", dest="wallet_path", default=None)
    ap.add_argument("--interval", type=float, default=60.0, help="seconds between rounds")
    ap.add_argument("--timeout", type=float, default=12.0)
    ap.add_argument("--batch", type=int, default=160)
    ap.add_argument("--difficulty", type=float, default=0.4)
    ap.add_argument("--weights-every", type=int, default=5, help="rounds between SetWeights")
    ap.add_argument("--state", default=str(Path.home() / ".sybil-sieve" / "validator_state.json"))
    ap.add_argument("--log-json", default=None, help="append per-round results here (testnet evidence)")
    ap.add_argument("--local-endpoints", action="store_true",
                    help="dial miners on 127.0.0.1:<published port> (validator and miners on one host behind NAT)")
    ap.add_argument("--dry-run", action="store_true", help="plan SetWeights but do not submit")
    return ap.parse_args()


async def main():
    a = parse()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    wallet = Wallet(name=a.wallet_name, hotkey=a.wallet_hotkey, **({"path": a.wallet_path} if a.wallet_path else {}))
    me = wallet.hotkey.ss58_address
    # validator-private seed: miners cannot precompute challenges. Keep it secret; rotate freely.
    secret = os.environ.get("SYBIL_SECRET") or secrets.token_hex(16)
    state = Path(a.state)
    state.parent.mkdir(parents=True, exist_ok=True)
    core = ValidatorCore()
    core.load(state)
    rnd = 0

    async with bt.Subtensor(a.network) as client:
        while True:
            mg = await client.subnets.metagraph(netuid=a.netuid)
            if me not in mg.hotkeys:
                sys.exit(f"validator hotkey {me} is not registered on netuid {a.netuid}")
            miners = [n for n in mg if n.axon and not n.axon.startswith("0.0.0.0") and n.hotkey != me]
            block = await client.block()
            ch = build_challenge(f"{secret}:{block}", rnd, batch_size=a.batch, difficulty=a.difficulty)
            req = LabelRequest(round=rnd, addresses=ch.addresses, txs=ch.txs)
            eps = [("127.0.0.1:" + n.axon.rsplit(":", 1)[1]) if a.local_endpoints else n.axon for n in miners]
            res = await transport.query(wallet, [(n.hotkey, ep) for n, ep in zip(miners, eps)], req, a.timeout)
            step = core.step(ch, [n.hotkey for n in miners], [r for r, _ in res])
            row = dict(round=rnd, block=block, wallets=len(ch.addresses),
                       miners=[dict(uid=n.uid, hotkey=n.hotkey, ok=bool(v), skill=round(float(s), 4),
                                    reward=round(float(w), 4), latency=round(t, 3))
                               for n, v, s, w, (_, t) in zip(miners, step["valid"], step["now"]["skill"],
                                                              step["now"]["reward"], res)])
            log.info("round %d block %d: %s", rnd, block,
                     " ".join(f"uid{m['uid']}={m['skill']:.3f}{'' if m['ok'] else '(no answer)'}" for m in row["miners"]))
            if a.log_json:
                with open(a.log_json, "a") as f:
                    f.write(json.dumps(row) + "\n")
            core.save(state)

            if rnd % a.weights_every == a.weights_every - 1 and miners:
                uids = [n.uid for n in mg]
                w = core.weights([n.hotkey for n in mg]).tolist()
                intent = bt.SetWeights(netuid=a.netuid, uids=uids, weights=w)
                if a.dry_run:
                    log.info("dry-run SetWeights plan: %s", await client.plan(intent, wallet))
                elif sum(w) > 0:
                    r = await client.execute(intent, wallet)
                    log.info("SetWeights %s %s", "ok" if r.success else "FAILED", "" if r.success else r.error)
            rnd += 1
            await asyncio.sleep(a.interval)


if __name__ == "__main__":
    asyncio.run(main())
