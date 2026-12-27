"""Thresh validator (bittensor v11).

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
import secrets
import sys
from pathlib import Path

import bittensor as bt
from bittensor.wallet import Wallet
from bittensor._transport.errors import StorageFunctionNotFound

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from thresh import alias, transport  # noqa: E402
from thresh.challenge import build_challenge, next_difficulty  # noqa: E402
from thresh.link import Link  # noqa: E402
from thresh.protocol import LabelRequest  # noqa: E402
from thresh.seeds import SeedChain, seed_for  # noqa: E402
from thresh.validator_core import ValidatorCore  # noqa: E402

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
    ap.add_argument("--auto-difficulty", action="store_true", help="make farms harder when the best miner has them solved (each round file says how hard it was)")
    ap.add_argument("--weights-every", type=int, default=5, help="rounds between SetWeights; most subnets accept one update per 100 blocks, about 20 minutes")
    ap.add_argument("--state", default=str(Path.home() / ".sybil-sieve" / "validator_state.json"))
    ap.add_argument("--log-json", default=None, help="append per-round results here (testnet evidence)")
    ap.add_argument("--local-endpoints", action="store_true",
                    help="dial miners on 127.0.0.1:<published port> (validator and miners on one host behind NAT)")
    ap.add_argument("--rounds-dir", default=None,
                    help="publish one JSON per round (revealed seed + every answer) so anyone can recompute the weights")
    ap.add_argument("--commit-seeds", action="store_true", help="publish the seed anchor on chain before the first round")
    ap.add_argument("--dry-run", action="store_true", help="plan SetWeights but do not submit")
    return ap.parse_args()


async def send_weights(client, wallet, intent, netuid: int, uids: list[int], w: list[float]) -> tuple[bool, str | None]:
    """Send one weight vector. A refusal, such as the chain's rate limit, is reported and never stops the validator."""
    try:
        try:
            r = await client.execute(intent, wallet)
        except StorageFunctionNotFound as e:
            # The intent's preflight reads storage that older runtimes (e.g. a pinned localnet) lack;
            # send the same vector as the raw extrinsic, max-upscaled to u16 like the SDK does.
            log.info("SetWeights intent unsupported by this runtime (%s); using raw set_weights", e)
            top = max(w)
            r = await client.submit_call(bt.calls.SubtensorModule.set_weights(
                netuid=netuid, dests=uids, weights=[round(x / top * 65535) for x in w], version_key=0),
                wallet, signer="hotkey")
    except (bt.ChainError, bt.RpcConnectionError, OSError) as e:
        return False, str(e)
    return bool(r.success), None if r.success else str(r.error)


RETRY = 5   # rounds to wait after a failed update


def next_send(rnd: int, ok: bool, every: int) -> int:
    return rnd + (every if ok else min(every, RETRY))


async def tip(client) -> tuple[int, str]:
    block = await client.block()
    return block, (await client.block_info(block)).hash


async def main():
    a = parse()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    wallet = Wallet(name=a.wallet_name, hotkey=a.wallet_hotkey, **({"path": a.wallet_path} if a.wallet_path else {}))
    me = wallet.hotkey.ss58_address
    chain = SeedChain()   # every round seed of this run is fixed now by one published hash (see seeds.py)
    state = Path(a.state)
    state.parent.mkdir(parents=True, exist_ok=True)
    core = ValidatorCore()
    core.load(state)
    rnd, difficulty, leader = 0, a.difficulty, []
    send_at = a.weights_every - 1

    async with Link(lambda: bt.Subtensor(a.network), (bt.RpcConnectionError, OSError)) as link:
        if a.commit_seeds:
            r = await link.client.execute(bt.SetChannelCommitment(netuid=a.netuid, data=f"sieve-seeds:{chain.anchor}"), wallet)
            if not r.success:
                sys.exit(f"seed commitment failed: {r.error}")
            log.info("seed anchor %s committed on chain", chain.anchor)
            after = await link.read(lambda c: c.block()) + 1
            await link.read(lambda c: c.wait_for_block(after))   # the first round must use a later block hash
        while True:
            mg = await link.read(lambda c: c.subnets.metagraph(netuid=a.netuid))
            if me not in mg.hotkeys:
                sys.exit(f"validator hotkey {me} is not registered on netuid {a.netuid}")
            miners = [n for n in mg if n.axon and not n.axon.startswith("0.0.0.0") and n.hotkey != me]
            block, block_hash = await link.read(tip)
            seed = seed_for(chain.link(rnd), block_hash)
            ch = build_challenge(seed, rnd, batch_size=a.batch, difficulty=difficulty)
            key = secrets.token_hex(16)   # each miner gets its own wallet names and order
            views = [alias.view(ch.addresses, ch.txs, key, n.hotkey) for n in miners]
            reqs = [LabelRequest(round=rnd, addresses=v[0], txs=v[1]) for v in views]
            eps = [("127.0.0.1:" + n.axon.rsplit(":", 1)[1]) if a.local_endpoints else n.axon for n in miners]
            res = await transport.query(wallet, [(n.hotkey, ep) for n, ep in zip(miners, eps)], reqs, a.timeout)
            res = [(alias.restore(r, v[2]), s) for (r, s), v in zip(res, views)]
            regs = [n.block_at_registration for n in miners]
            step = core.step(ch, [n.hotkey for n in miners], [r for r, _ in res], regs)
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
            if a.rounds_dir:
                Path(a.rounds_dir).mkdir(parents=True, exist_ok=True)
                Path(a.rounds_dir, f"round_{rnd:05d}.json").write_text(json.dumps(dict(
                    round=rnd, block=block, block_hash=block_hash, anchor=chain.anchor, link=chain.link(rnd), seed=seed, batch=a.batch, difficulty=difficulty, generator=2,
                    hotkeys=[n.hotkey for n in miners], uids=[n.uid for n in miners], reg_blocks=regs, payout=core.payout,
                    answers=[r for r, _ in res])))

            if a.auto_difficulty and step["valid"].any():
                leader.append(float(step["now"]["skill"].max()))
                harder = next_difficulty(difficulty, leader)
                if harder != difficulty:
                    log.info("difficulty %.2f -> %.2f", difficulty, harder)
                    difficulty, leader = harder, []   # judge the new level on its own rounds

            if rnd >= send_at and miners:
                send_at = rnd + a.weights_every
                uids = [n.uid for n in mg]
                w = core.weights([n.hotkey for n in mg]).tolist()
                intent = bt.SetWeights(netuid=a.netuid, uids=uids, weights=w)
                if a.dry_run:
                    log.info("dry-run SetWeights plan: %s", await link.client.plan(intent, wallet))
                elif sum(w) > 0:
                    ok, error = await send_weights(link.client, wallet, intent, a.netuid, uids, w)
                    send_at = next_send(rnd, ok, a.weights_every)
                    log.info("SetWeights %s %s", "ok" if ok else "FAILED", error or "")
                    if a.log_json:  # what was submitted, so it can be compared with what the chain stored
                        with open(a.log_json, "a") as f:
                            f.write(json.dumps(dict(set_weights=dict(round=rnd, block=await link.read(lambda c: c.block()), uids=uids, hotkeys=[n.hotkey for n in mg],
                                                                     weights=w, ok=ok,
                                                                     error=error))) + "\n")
            rnd += 1
            await asyncio.sleep(a.interval)


if __name__ == "__main__":
    asyncio.run(main())
