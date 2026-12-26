"""A desk for claimants: the owner of a wallet, and nobody else, can see its verdict and answer it.

    python -m sybil_sieve.appeals scores.csv --name "Spring airdrop" --origin https://claim.example.org --appeals appeals.jsonl

    GET  /v1/message?wallet=0x...            text to sign in your wallet, valid for 10 minutes
    POST /v1/mine     {message, signature}   verdict and main clue of the wallet that signed
    POST /v1/appeal   {message, signature, text, also: [{message, signature}]}     one appeal per wallet
    POST /v1/gate     {wallet} with a key    verdict for your own server, for example at the moment of a claim

scores.csv comes from sybil_sieve.scan --out. The list itself is never sent. "also" holds signatures of other wallets the same person owns, so
naming your own wallets needs no trust. Signing proves control of a key. It moves nothing, and no key or seed phrase is ever asked for.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hmac
import json
import os
import re
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from sybil_sieve.ethsig import signer

LIFE, MAX_TEXT, MAX_ALSO, MAX_BYTES = 600, 2000, 10, 30_000
ADDRESS = re.compile(r"0x[0-9a-f]{40}")


class Desk:
    def __init__(self, scores: dict[str, tuple[str, str]], name: str, out: Path, secret: bytes | None = None):
        self.scores, self.name, self.out = scores, name, out
        self.secret, self.lock = secret or secrets.token_bytes(32), threading.Lock()
        self.asked = {json.loads(line)["wallet"] for line in out.read_text().splitlines()} if out.exists() else set()

    def _text(self, wallet: str, until: int) -> str:
        body = f"{self.name}: show me the result of my wallet.\nThis moves no funds.\n\nWallet: {wallet}\nValid until: {dt.datetime.fromtimestamp(until, dt.timezone.utc):%Y-%m-%d %H:%M:%S} UTC"
        return f"{body}\nCode: {hmac.new(self.secret, body.encode(), 'sha256').hexdigest()[:32]}"

    def message(self, wallet: str, now: float | None = None) -> str:
        wallet = wallet.lower()
        if not ADDRESS.fullmatch(wallet):
            raise ValueError("Write the wallet as 0x and 40 characters.")
        return self._text(wallet, int(now or time.time()) + LIFE)

    def owner(self, message, signature, now: float | None = None) -> str:
        """The wallet that signed a message we wrote ourselves, not long ago."""
        m = re.search(r"\nWallet: (0x[0-9a-f]{40})\nValid until: ([\d: -]{19}) UTC\n", message) if isinstance(message, str) and isinstance(signature, str) else None
        if not m:
            raise ValueError("Ask for a message first and sign it unchanged.")
        until = int(dt.datetime.strptime(m[2], "%Y-%m-%d %H:%M:%S").replace(tzinfo=dt.timezone.utc).timestamp())
        if not hmac.compare_digest(self._text(m[1], until).encode(), message.encode()):
            raise ValueError("Ask for a message first and sign it unchanged.")
        if until < (now or time.time()):
            raise ValueError("This message has expired. Ask for a new one.")
        if signer(message, signature) != m[1]:
            raise ValueError("The signature does not belong to this wallet.")
        return m[1]

    def result(self, wallet: str) -> dict:
        found = self.scores.get(wallet)
        return dict(wallet=wallet, listed=found is not None, verdict=found and found[0], clue=found and found[1], appealed=wallet in self.asked)

    def appeal(self, body: dict) -> dict:
        wallet, text, also = self.owner(body.get("message"), body.get("signature")), body.get("text"), body.get("also") or []
        if not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT:
            raise ValueError(f"Write 1 to {MAX_TEXT} characters.")
        if not isinstance(also, list) or len(also) > MAX_ALSO or not all(isinstance(x, dict) for x in also):
            raise ValueError(f"Add at most {MAX_ALSO} other wallets.")
        if wallet not in self.scores:
            raise ValueError("This wallet is not on the list, so there is nothing to appeal.")
        mine = sorted({self.owner(x.get("message"), x.get("signature")) for x in also} - {wallet})
        with self.lock:
            if wallet in self.asked:
                raise ValueError("We already have an appeal for this wallet.")
            verdict, clue = self.scores[wallet]
            with self.out.open("a") as f:
                f.write(json.dumps(dict(time=int(time.time()), wallet=wallet, verdict=verdict, clue=clue, text=text.strip(), also_owns=mine)) + "\n")
            self.asked.add(wallet)
        return self.result(wallet)


def load(path: Path) -> dict[str, tuple[str, str]]:
    with path.open(newline="") as f:
        return {r["wallet"].lower(): (r["verdict"], r["main_clue"]) for r in csv.DictReader(f)}


def server(port: int, desk: Desk, origin: str = "", key: str = "", host: str = "127.0.0.1") -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        timeout = 20

        def send(self, code: int, body: dict | None):
            data = b"" if body is None else json.dumps(body).encode()
            self.send_response(code)
            head = {"Content-Type": "application/json", "Content-Length": len(data), "Cache-Control": "no-store", "Vary": "Origin"}
            if origin and self.headers.get("Origin") == origin:
                head |= {"Access-Control-Allow-Origin": origin, "Access-Control-Allow-Headers": "Content-Type", "Access-Control-Allow-Methods": "GET, POST"}
            for k, v in head.items():
                self.send_header(k, str(v))
            self.end_headers()
            self.wfile.write(data)

        def do_OPTIONS(self):
            self.send(204, None)

        def do_GET(self):
            url = urlsplit(self.path)
            if url.path == "/health":
                return self.send(200, dict(ok=True))
            if url.path != "/v1/message":
                return self.send(404, dict(error="Not found."))
            try:
                self.send(200, dict(message=desk.message(parse_qs(url.query).get("wallet", [""])[0])))
            except ValueError as e:
                self.send(400, dict(error=str(e)))

        def do_POST(self):
            size = self.headers.get("Content-Length", "")
            if not size.isdigit() or int(size) > MAX_BYTES:
                self.close_connection = True
                return self.send(413, dict(error="Too long."))
            raw = self.rfile.read(int(size))
            try:
                body = json.loads(raw)
                if not isinstance(body, dict):
                    raise ValueError("Send a JSON object.")
                if self.path == "/v1/mine":
                    return self.send(200, desk.result(desk.owner(body.get("message"), body.get("signature"))))
                if self.path == "/v1/appeal":
                    return self.send(200, desk.appeal(body))
                if self.path == "/v1/gate":
                    if not key or not hmac.compare_digest(self.headers.get("Authorization", "").encode(), f"Bearer {key}".encode()):
                        return self.send(401, dict(error="Unknown key."))
                    return self.send(200, desk.result(str(body.get("wallet", "")).lower()))
                self.send(404, dict(error="Not found."))
            except (ValueError, RecursionError) as e:
                self.send(400, dict(error=str(e)))

        def log_message(self, *_):
            pass

    return ThreadingHTTPServer((host, port), Handler)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(prog="python -m sybil_sieve.appeals")
    ap.add_argument("scores", type=Path)
    ap.add_argument("--name", required=True, help="shown in the message people sign")
    ap.add_argument("--origin", default="", help="the claim page that may call this desk from a browser")
    ap.add_argument("--appeals", type=Path, default=Path("appeals.jsonl"))
    ap.add_argument("--port", type=int, default=8092)
    ap.add_argument("--host", default="127.0.0.1", help="keep the default and put a TLS proxy in front")
    a = ap.parse_args()
    print(f"listening on http://{a.host}:{a.port}", flush=True)
    server(a.port, Desk(load(a.scores), a.name, a.appeals), a.origin, os.environ.get("SIEVE_GATE_KEY", ""), a.host).serve_forever()
