"""Read the validator's weight row back from the chain and compare it with what the validator logged.

    python scripts/localnet/readback.py --netuid 2 [--network ws://127.0.0.1:9944] [--log logs/localnet/rounds.jsonl]

Writes results/localnet_proof.json and exits non-zero if the stored row doesn't match the last
successful submission (tolerance: u16 rounding, 1/65535 per weight).
"""
from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

import bittensor as bt


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--netuid", type=int, required=True)
    ap.add_argument("--network", default="ws://127.0.0.1:9944")
    ap.add_argument("--log", default="logs/localnet/rounds.jsonl")
    ap.add_argument("--out", default="results/localnet_proof.json")
    a = ap.parse_args()
    rows = [json.loads(l) for l in Path(a.log).read_text().splitlines() if l.strip()]
    sets = [r["set_weights"] for r in rows if "set_weights" in r and r["set_weights"]["ok"]]
    if not sets:
        raise SystemExit("no successful SetWeights in the log yet")
    last = sets[-1]
    async with bt.Subtensor(a.network) as c:
        block = await c.block()
        raw = await c.query_map(("SubtensorModule", "Weights"), [a.netuid])  # (validator_uid -> [(miner_uid, u16)])
        stored = {}
        for k, v in raw:
            k, v = getattr(k, "value", k), getattr(v, "value", v)
            stored[int(k[-1] if isinstance(k, (list, tuple)) else k)] = [(int(d), int(w)) for d, w in v]
        mg = await c.subnets.metagraph(netuid=a.netuid)
    me = [n.uid for n in mg if n.validator_permit or n.uid == 0]
    vuid = 0 if 0 in stored else (me[0] if me else min(stored))
    row = dict(stored.get(vuid, []))
    tot = sum(row.values()) or 1
    chain = {u: row.get(u, 0) / tot for u in last["uids"]}
    sent_tot = sum(last["weights"]) or 1
    sent = {u: w / sent_tot for u, w in zip(last["uids"], last["weights"])}
    diff = max(abs(chain[u] - sent[u]) for u in last["uids"])
    proof = dict(network=a.network, netuid=a.netuid, read_at_block=block, validator_uid=vuid,
                 submitted=dict(round=last["round"], block=last["block"], weights=sent),
                 on_chain_u16=row, on_chain_normalized=chain, max_abs_diff=diff,
                 successful_sets=len(sets), rounds=sum(1 for r in rows if "round" in r and "miners" in r),
                 match=diff <= 2 / 65535)
    Path(a.out).write_text(json.dumps(proof, indent=2))
    print(json.dumps({k: proof[k] for k in ("netuid", "validator_uid", "successful_sets", "rounds", "max_abs_diff", "match")}))
    print("submitted:", {u: round(x, 4) for u, x in sent.items()})
    print("on chain: ", {u: round(x, 4) for u, x in chain.items()})
    raise SystemExit(0 if proof["match"] else 1)


if __name__ == "__main__":
    asyncio.run(main())
