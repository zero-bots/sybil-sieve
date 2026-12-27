"""Thresh miner (bittensor v11).

Publishes its endpoint with the ServeAxon intent, then answers signed POST /label requests
from validators that hold a validator permit on the subnet.

    python neurons/miner.py --netuid <N> --network test --wallet.name sybil-miner --wallet.hotkey m1 \
        --port 8091 --external-ip <your public ip> --strategy graph
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import runpy
import sys
from pathlib import Path

import bittensor as bt
from bittensor.wallet import Wallet

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from thresh import transport  # noqa: E402
from thresh.link import Link  # noqa: E402
from thresh.protocol import LabelRequest  # noqa: E402
from thresh.strategies import STRATEGIES  # noqa: E402

log = logging.getLogger("miner")
REFRESH_S = 120


def parse():
    ap = argparse.ArgumentParser()
    ap.add_argument("--netuid", type=int, required=True)
    ap.add_argument("--network", default="test")
    ap.add_argument("--wallet.name", dest="wallet_name", default="sybil-miner")
    ap.add_argument("--wallet.hotkey", dest="wallet_hotkey", default="default")
    ap.add_argument("--wallet.path", dest="wallet_path", default=None)
    ap.add_argument("--port", type=int, default=8091)
    ap.add_argument("--external-ip", default=None, help="IP published on chain (required unless --no-serve)")
    ap.add_argument("--strategy", default="graph", choices=["crowd", "graph", "baseline"])
    ap.add_argument("--model", type=Path, default=None, help="your own file with predict(addresses, txs), used instead of --strategy")
    ap.add_argument("--no-serve", action="store_true", help="skip the ServeAxon transaction (already published)")
    return ap.parse_args()


async def main():
    a = parse()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    wallet = Wallet(name=a.wallet_name, hotkey=a.wallet_hotkey, **({"path": a.wallet_path} if a.wallet_path else {}))
    me = wallet.hotkey.ss58_address
    model, name = STRATEGIES[a.strategy], a.strategy
    if a.model:
        name, own = a.model.stem, runpy.run_path(str(a.model))["predict"]
        model = lambda ws, txs: out if isinstance(out := own(ws, txs), tuple) else (out, {})  # noqa: E731
    allowed: set[str] = set()

    async with Link(lambda: bt.Subtensor(a.network), (bt.RpcConnectionError, OSError)) as link:
        mg = await link.read(lambda c: c.subnets.metagraph(netuid=a.netuid))
        if me not in mg.hotkeys:
            sys.exit(f"hotkey {me} is not registered on netuid {a.netuid}: run `btcli subnets register --netuid {a.netuid}` first")
        if not a.no_serve:
            if not a.external_ip:
                sys.exit("--external-ip is required to publish the endpoint")
            res = await link.client.execute(bt.ServeAxon(netuid=a.netuid, ip=a.external_ip, port=a.port), wallet)
            if not res.success:
                sys.exit(f"ServeAxon failed: {res.error}")
            log.info("endpoint %s:%d published for %s", a.external_ip, a.port, me)

        async def handle(req: LabelRequest) -> dict:
            preds, reasons = model(req.addresses, [t.model_dump() for t in req.txs])
            log.info("round %d: labelled %d wallets", req.round, len(preds))
            return {"predictions": preds, "reasons": reasons, "model": f"thresh/{name}"}

        runner = await transport.serve(wallet, handle, lambda hk: hk in allowed, "0.0.0.0", a.port)
        log.info("miner uid %d listening on :%d", mg.hotkeys.index(me), a.port)
        try:
            while True:  # caller policy: only hotkeys with a validator permit on this subnet
                mg = await link.read(lambda c: c.subnets.metagraph(netuid=a.netuid))
                allowed.clear()
                allowed.update(n.hotkey for n in mg.validators)
                await asyncio.sleep(REFRESH_S)
        finally:
            await runner.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
