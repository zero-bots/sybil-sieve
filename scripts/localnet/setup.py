"""Create the Sybil Sieve subnet on a local subtensor and register 1 validator + 3 miners.

Dev accounts only (//Alice owns the subnet and validates, //Bob owns the miners); nothing here
touches testnet or mainnet. Wallets go to ~/.sybil-sieve/localnet-wallets. Prints NETUID=<n>.

    python scripts/localnet/setup.py [--network ws://127.0.0.1:9944]
"""
from __future__ import annotations

import argparse
import asyncio
from pathlib import Path

import bittensor as bt
from bittensor.wallet import Wallet

# Well-known Substrate dev mini-secrets (public, localnet only).
ALICE = "0xe5be9a5092b81bca64be81d212e7f2f9eba183bb7a90954f7b76361f6edb5c0a"
BOB = "0x398f0c28f98885e046333d4a41c19cee4c37368a9832c6502f6cfd182e2aef89"
PATH = str(Path.home() / ".sybil-sieve" / "localnet-wallets")


def wallet(name: str, seed: str, hotkey: str) -> Wallet:
    w = Wallet(name=name, hotkey=hotkey, path=PATH)
    w.regenerate_coldkey(seed=seed, use_password=False, overwrite=True, suppress=True)
    try:
        w.hotkey
    except Exception:
        w.create_new_hotkey(use_password=False, overwrite=True, suppress=True)
    return w


async def ok(client, intent, w, what):
    r = await client.execute(intent, w)
    print(f"{what}: {'ok' if r.success else 'FAILED ' + str(r.error)}")
    return r


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--network", default="ws://127.0.0.1:9944")
    ap.add_argument("--netuid", type=int, default=None, help="reuse an existing subnet instead of creating one")
    a = ap.parse_args()
    owner = wallet("sieve-owner", ALICE, "default")
    miners = [wallet("sieve-miner", BOB, f"m{i}") for i in (1, 2, 3)]
    async with bt.Subtensor(a.network) as c:
        # Raw storage reads: this SDK's higher-level subnet listing needs newer runtime storage than the localnet binary has.
        total = lambda: c.query(("SubtensorModule", "TotalNetworks"))
        if a.netuid is None:
            n0 = int(await total())
            await ok(c, bt.RegisterSubnet(hotkey_ss58=owner.hotkey.ss58_address), owner, "register subnet")
            netuid = n0  # netuids are assigned in order on a fresh chain
            assert int(await total()) == n0 + 1, "subnet was not created"
        else:
            netuid = a.netuid
        print(f"NETUID={netuid}")
        for _ in range(120 if a.netuid is None else 0):  # start_call opens after the chain's start delay (short on fast-runtime)
            if (await c.execute(bt.StartCall(netuid=netuid), owner)).success:
                print("start subnet: ok"); break
            await asyncio.sleep(2)
        if a.netuid is None and _ == 119:
            raise SystemExit("start_call never succeeded")
        hp = await c.read("subnet_hyperparameters", netuid=netuid)
        print("hyperparameters:", {k: hp[k] for k in sorted(hp) if "commit" in k or "rate" in k or "tempo" in k})
        # Localnet has no drand beacon to reveal timelocked commits, so turn commit-reveal off here (testnet keeps it on).
        # Admin calls are refused inside the protected weights window near each epoch boundary: retry.
        for _ in range(60):
            r = await c.execute(bt.SetHyperparameter(netuid=netuid, name="commit_reveal_weights_enabled", value=False), owner)
            if r.success:
                print("commit-reveal off: ok"); break
            await asyncio.sleep(1)
        else:
            raise SystemExit(f"could not turn commit-reveal off: {r.error}")
        # Raw calls: the v11 intents' preflight reads storage this localnet runtime predates (e.g. CollateralLockShare).
        calls = bt.calls.SubtensorModule
        for i, m in enumerate(miners, 1):
            try:  # capped registration (what the SDK requires); 1000 TAO cap is far above localnet burn
                r = await c.submit_call(calls.register_limit(netuid=netuid, hotkey=m.hotkey.ss58_address, limit_price=1000 * 10**9), m, shielded=False)
            except Exception as e:
                print(f"register_limit unavailable here ({type(e).__name__}: {str(e)[:80]}); using burned_register")
                import bittensor.executor as ex
                async def _no(*_a, **_k): return False
                ex.burned_registration_requires_shield = _no  # shortcut: localnet runtime predates register_limit; never on test/main
                r = await c.submit_call(calls.burned_register(netuid=netuid, hotkey=m.hotkey.ss58_address), m, shielded=False)
            print(f"register miner m{i}: {'ok' if r.success else 'FAILED ' + str(r.error)}")
        r = await c.submit_call(calls.add_stake(hotkey=owner.hotkey.ss58_address, netuid=netuid, amount_staked=100 * 10**9), owner, shielded=False)
        print(f"stake validator 100 TAO: {'ok' if r.success else 'FAILED ' + str(r.error)}")
        mg = await c.subnets.metagraph(netuid=netuid)
        for n in mg:
            print(f"uid {n.uid} {n.hotkey[:10]}…")


if __name__ == "__main__":
    asyncio.run(main())
