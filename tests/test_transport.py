"""Signed HTTP round-trip between a real validator hotkey and a real miner server."""
import asyncio

import aiohttp
from bittensor import http_auth
from bittensor.wallet import Wallet

from sybil_sieve import transport
from sybil_sieve.challenge import build_challenge
from sybil_sieve.protocol import ROUTE, LabelRequest, to_vector
from sybil_sieve.strategies import STRATEGIES

PORT = 18990


def wallet(tmp, name):
    w = Wallet(name=name, hotkey="default", path=str(tmp))
    w.create_new_coldkey(use_password=False, suppress=True)
    w.create_new_hotkey(use_password=False, suppress=True)
    return w


def test_signed_roundtrip_policy_and_tamper(tmp_path):
    vali, miner, stranger = (wallet(tmp_path, n) for n in ("v", "m", "s"))
    ch = build_challenge("t", 0, batch_size=60)
    req = LabelRequest(round=0, addresses=ch.addresses, txs=ch.txs)

    async def handle(r):
        p, why = STRATEGIES["baseline"](r.addresses, [t.model_dump() for t in r.txs])
        return {"predictions": p, "reasons": why}

    async def run():
        runner = await transport.serve(miner, handle, lambda hk: hk == vali.hotkey.ss58_address, "127.0.0.1", PORT)
        target = [(miner.hotkey.ss58_address, f"127.0.0.1:{PORT}")]
        try:
            ok = (await transport.query(vali, target, req))[0][0]
            refused = (await transport.query(stranger, target, req))[0][0]
            # signature over the original body, then the body is swapped in flight
            body = req.model_dump_json().encode()
            h = http_auth.sign(vali, method="POST", path=ROUTE, body=body, receiver_ss58=miner.hotkey.ss58_address)
            async with aiohttp.ClientSession() as s:
                async with s.post(f"http://127.0.0.1:{PORT}{ROUTE}", data=body.replace(b'"round":0', b'"round":9'),
                                  headers=h) as r:
                    tampered = r.status
                async with s.post(f"http://127.0.0.1:{PORT}{ROUTE}", data=body, headers=h) as r:
                    first = r.status
                async with s.post(f"http://127.0.0.1:{PORT}{ROUTE}", data=body, headers=h) as r:
                    replay = r.status
            return ok, refused, tampered, first, replay
        finally:
            await runner.cleanup()

    ok, refused, tampered, first, replay = asyncio.run(run())
    assert to_vector(ch.addresses, ok) is not None
    assert refused is None
    assert tampered == 401 and first == 200 and replay == 401


def test_to_vector_rejects_bad_answers():
    addrs = ["a", "b"]
    assert to_vector(addrs, {"predictions": {"a": 0.1, "b": 0.9}}) is not None
    assert to_vector(addrs, {"predictions": {"a": 0.1}}) is None
    assert to_vector(addrs, {"predictions": {"a": 0.1, "b": 1.5}}) is None
    assert to_vector(addrs, {"predictions": {"a": 0.1, "b": float("nan")}}) is None
    assert to_vector(addrs, None) is None and to_vector(addrs, {"x": 1}) is None
