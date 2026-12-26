"""Local end-to-end run: real hotkeys, real signed HTTP between validator and 11 miners,
the same ValidatorCore the testnet validator uses. Only the chain is absent: instead of
SetWeights the computed weights are written to results/local_run.json.

    python sim/run_local.py --rounds 40
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from bittensor.wallet import Wallet

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sybil_sieve import alias, transport  # noqa: E402
from sybil_sieve.challenge import build_challenge  # noqa: E402
from sybil_sieve.protocol import LabelRequest  # noqa: E402
from sybil_sieve.seeds import SeedChain, seed_for  # noqa: E402
from sybil_sieve.strategies import STRATEGIES  # noqa: E402
from sybil_sieve.validator_core import ValidatorCore  # noqa: E402

# (miner name, strategy). copy_1/copy_2 are clones of the public baseline on extra hotkeys.
MINERS = [("graph", "graph"), ("baseline", "baseline"), ("copy_1", "baseline"), ("copy_2", "baseline"),
          ("noisy", "noisy"), ("slot_only", "slot_only"), ("random", "random"), ("constant", "constant"),
          ("always_bot", "always_bot"), ("inverted", "inverted"), ("slowpoke", "baseline")]
HONEST = {"graph", "baseline", "copy_1", "copy_2"}
TIMEOUT = 6.0


def throwaway_wallet(path: str, name: str) -> Wallet:
    w = Wallet(name=name, hotkey="default", path=path)
    w.create_new_coldkey(use_password=False, suppress=True, overwrite=True)
    w.create_new_hotkey(use_password=False, suppress=True, overwrite=True)
    return w


def handler_for(name: str, strategy: str):
    fn = STRATEGIES[strategy]

    async def handle(req: LabelRequest) -> dict:
        if name == "slowpoke":
            await asyncio.sleep(TIMEOUT + 2)
        preds, reasons = fn(req.addresses, [t.model_dump() for t in req.txs])
        return {"predictions": preds, "reasons": reasons, "model": strategy}
    return handle


def _commit() -> str:
    import subprocess
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    except OSError:
        return "unknown"


async def main(rounds: int, secret: str, base_port: int, out: Path):
    tmp = tempfile.mkdtemp(prefix="sybil-sieve-wallets-")   # keys never touch the repo
    vali = throwaway_wallet(tmp, "validator")
    miners = [(n, s, throwaway_wallet(tmp, f"miner_{n}")) for n, s in MINERS]
    allow = lambda hk: hk == vali.hotkey.ss58_address     # stands in for the validator-permit policy
    runners = [await transport.serve(w, handler_for(n, s), allow, "127.0.0.1", base_port + i)
               for i, (n, s, w) in enumerate(miners)]
    targets = [(w.hotkey.ss58_address, f"127.0.0.1:{base_port + i}") for i, (_, _, w) in enumerate(miners)]
    hotkeys = [t[0] for t in targets]
    names = [n for n, _, _ in miners]

    # negative control: a stranger's signed request must be refused by the miner
    stranger = throwaway_wallet(tmp, "stranger")
    probe = LabelRequest(round=-1, addresses=[], txs=[])
    refused = (await transport.query(stranger, targets[:1], probe, TIMEOUT))[0][0] is None

    chain = SeedChain(length=rounds, root=secret)
    core = ValidatorCore()
    log, book = [], []
    t_start = time.time()
    for r in range(rounds):
        # no chain here, so the round number stands in for the block hash the testnet validator mixes in
        ch = build_challenge(seed_for(chain.link(r), f"local:{r}"), r)
        views = [alias.view(ch.addresses, ch.txs, f"{secret}:{r}", hk) for hk in hotkeys]
        reqs = [LabelRequest(round=r, addresses=v[0], txs=v[1]) for v in views]
        res = await transport.query(vali, targets, reqs, TIMEOUT)
        res = [(alias.restore(a, v[2]), s) for (a, s), v in zip(res, views)]
        step = core.step(ch, hotkeys, [a for a, _ in res])
        w = core.weights(hotkeys)
        # enough to replay the scoring in a browser: answers in 1/10000, None for a miner that failed the round
        book.append(dict(link=chain.link(r), labels=ch.labels.tolist(), status=ch.status.tolist(), answers=[
            None if not ok else np.rint(p * 1e4).astype(int).tolist() for ok, p in zip(step["valid"], step["preds"])]))
        log.append(dict(round=r, wallets=len(ch.addresses), bots=int(ch.labels.sum()), txs=len(ch.txs),
                        valid=step["valid"].tolist(), skill=step["now"]["skill"].round(4).tolist(),
                        reward=step["now"]["reward"].round(4).tolist(),
                        copy_groups=[[names[i] for i in g] for g in step["now"]["copy_groups"]],
                        matured=len(step["matured"]), latency=[round(s, 3) for _, s in res],
                        weights=w.round(5).tolist()))
        print(f"round {r:3d}  wallets={len(ch.addresses)} bots={int(ch.labels.sum())}  "
              + "  ".join(f"{n}={x:.3f}" for n, x in zip(names, w)), flush=True)
    for rn in runners:
        await rn.cleanup()
    out.mkdir(parents=True, exist_ok=True)
    result = dict(miners=names, honest=sorted(HONEST), rounds=rounds, anchor=chain.anchor,
                  stranger_refused=refused, seconds=round(time.time() - t_start, 1), log=log,
                  final_weights=dict(zip(names, core.weights(hotkeys).round(5).tolist())),
                  payout=core.payout, code_commit=_commit())
    (out / "local_run.json").write_text(json.dumps(result, indent=1))
    (out / "local_book.json").write_text(json.dumps(dict(anchor=chain.anchor, miners=names, rounds=book), separators=(",", ":")))
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rounds", type=int, default=40)
    ap.add_argument("--secret", default="local-demo")
    ap.add_argument("--port", type=int, default=18091)
    ap.add_argument("--out", default=str(ROOT / "results"))
    a = ap.parse_args()
    asyncio.run(main(a.rounds, a.secret, a.port, Path(a.out)))
