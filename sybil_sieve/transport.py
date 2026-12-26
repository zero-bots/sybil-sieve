"""HTTP transport for v11: aiohttp server (miner) and client (validator), both hotkey-signed
with bittensor.http_auth (btauth/1: receiver-bound, timestamped, replay-protected)."""
from __future__ import annotations

import asyncio
import json
import time
from typing import Awaitable, Callable

import aiohttp
from aiohttp import web
import bittensor as bt
from bittensor import http_auth

from .protocol import ROUTE, LabelRequest

Handler = Callable[[LabelRequest], Awaitable[dict]]
CallerPolicy = Callable[[str], bool]   # verified caller hotkey -> allowed?


def make_app(wallet, handler: Handler, allow: CallerPolicy) -> web.Application:
    me = wallet.hotkey.ss58_address
    nonces = http_auth.InMemoryNonceStore()

    async def label(request: web.Request) -> web.Response:
        body = await request.read()
        try:
            caller = http_auth.verify(request.headers, body, method=request.method, path=request.path_qs,
                                      self_hotkey_ss58=me, expected_crypto_type=bt.CRYPTO_SR25519,
                                      nonce_store=nonces)
        except http_auth.AuthError as e:
            return web.json_response({"error": type(e).__name__}, status=401)
        if not allow(caller.hotkey_ss58):
            return web.json_response({"error": "caller not allowed"}, status=403)
        try:
            req = LabelRequest.model_validate_json(body)
        except Exception:
            return web.json_response({"error": "bad request"}, status=400)
        return web.json_response(await handler(req))

    app = web.Application(client_max_size=32 * 1024 * 1024)
    app.router.add_post(ROUTE, label)
    return app


async def serve(wallet, handler: Handler, allow: CallerPolicy, host: str, port: int) -> web.AppRunner:
    runner = web.AppRunner(make_app(wallet, handler, allow), access_log=None)
    await runner.setup()
    await web.TCPSite(runner, host, port).start()
    return runner


async def query(wallet, targets: list[tuple[str, str]], req: LabelRequest | list[LabelRequest], timeout: float = 12.0):
    """targets: [(miner_hotkey, "ip:port")]. req: one request for everyone, or one per target. Returns [(json|None, seconds)] in the same order."""
    reqs = req if isinstance(req, list) else [req] * len(targets)

    async def one(session, hotkey, endpoint, r):
        body = r.model_dump_json().encode()
        t0 = time.perf_counter()
        headers = http_auth.sign(wallet, method="POST", path=ROUTE, body=body, receiver_ss58=hotkey)
        headers["Content-Type"] = "application/json"
        try:
            async with session.post(f"http://{endpoint}{ROUTE}", data=body, headers=headers) as resp:
                data = json.loads(await resp.read()) if resp.status == 200 else None
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
            data = None
        return data, time.perf_counter() - t0

    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=timeout)) as s:
        return await asyncio.gather(*(one(s, hk, ep, r) for (hk, ep), r in zip(targets, reqs)))
