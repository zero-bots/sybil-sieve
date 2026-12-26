"""A small HTTP API around the open graph miner. Standard library only, nothing is written to disk.

    python -m sybil_sieve.api --port 8090
    curl -H "Authorization: Bearer trial" -d '{"csv": ["from,to,timestamp\\n..."]}' http://127.0.0.1:8090/v1/scan

Body: {"csv": [text], "wallets": [address], "exchanges": [address], "threshold": 0.5}
Keys come from the SIEVE_KEYS variable as name:key:wallets_per_day, separated by commas. With no keys set, the key "trial" may score
100 wallets a day. The operator can set one webhook address, which receives totals only and never a wallet address.
"""
from __future__ import annotations

import argparse
import hmac
import json
import os
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from sybil_sieve import scan

MAX_BYTES = 20_000_000


class Quota:
    """Wallets per key and UTC day, held in memory."""

    def __init__(self, spec: str = ""):
        self.keys = {k: (name, int(n)) for name, k, n in (x.split(":") for x in spec.split(",") if x)} or {"trial": ("trial", 100)}
        self.used: dict[tuple[str, int], int] = {}
        self.lock = threading.Lock()

    def name(self, given: str) -> str | None:
        found = None
        for k, (name, _) in self.keys.items():
            if hmac.compare_digest(k.encode(), given.encode()):
                found = name
        return found

    def take(self, name: str, n: int, now: float | None = None) -> int:
        """Wallets left after this call, or -1 when it does not fit. A call that does not fit costs nothing."""
        day, limit = int((now or time.time()) // 86400), next(m for x, m in self.keys.values() if x == name)
        with self.lock:
            self.used = {k: v for k, v in self.used.items() if k[1] == day}
            left = limit - self.used.get((name, day), 0) - n
            if left >= 0:
                self.used[name, day] = limit - left
            return max(left, -1)


def ask(body: dict) -> dict:
    """Checks a request body and scores it. Raises ValueError with a message for the caller."""
    if not isinstance(body, dict):
        raise ValueError("Send a JSON object.")
    csv, at = body.get("csv"), body.get("threshold", 0.5)
    csv = [csv] if isinstance(csv, str) else csv
    lists = [body.get("wallets") or [], body.get("exchanges") or []]
    if not csv or not all(isinstance(x, str) for x in csv):
        raise ValueError('"csv" must hold the text of one or more transaction exports.')
    if not all(isinstance(x, list) and all(isinstance(a, str) for a in x) for x in lists):
        raise ValueError('"wallets" and "exchanges" must be lists of addresses.')
    if isinstance(at, bool) or not isinstance(at, (int, float)) or not 0 < at < 1:
        raise ValueError('"threshold" must be a number between 0 and 1.')
    return scan.report(csv, lists[0] or None, lists[1], at)


def totals(rep: dict) -> dict:
    return {k: v for k, v in rep.items() if k != "results"}


def notify(url: str, rep: dict, event: str = "scan.finished") -> None:
    req = urllib.request.Request(url, json.dumps(dict(event=event, **totals(rep))).encode(), {"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=10).close()
    except OSError as e:
        print(f"webhook failed: {e}", flush=True)


def server(port: int, quota: Quota, webhook: str | None = None, host: str = "127.0.0.1") -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        timeout = 30

        def send(self, code: int, body: dict, **head):
            data = json.dumps(body).encode()
            self.send_response(code)
            for k, v in {"Content-Type": "application/json", "Content-Length": len(data), "Cache-Control": "no-store", **head}.items():
                self.send_header(k.replace("_", "-"), str(v))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            self.send(200, dict(ok=True)) if self.path == "/health" else self.send(404, dict(error="Not found."))

        def do_POST(self):
            size = self.headers.get("Content-Length", "")
            if not size.isdigit() or int(size) > MAX_BYTES:
                self.close_connection = True
                return self.send(413, dict(error=f"Send a Content-Length of at most {MAX_BYTES} bytes."), Connection="close")
            raw = self.rfile.read(int(size))
            if self.path != "/v1/scan":
                return self.send(404, dict(error="Not found."))
            name = quota.name(self.headers.get("Authorization", "").removeprefix("Bearer "))
            if not name:
                return self.send(401, dict(error="Unknown key."))
            try:
                rep = ask(json.loads(raw))
            except (ValueError, RecursionError) as e:
                return self.send(400, dict(error=str(e)))
            left = quota.take(name, rep["wallets"])
            if left < 0:
                return self.send(429, dict(error=f"This scan has {rep['wallets']} wallets, more than your key has left today."))
            if webhook:
                threading.Thread(target=notify, args=(webhook, rep), daemon=True).start()
            self.send(200, rep, X_Wallets_Left=left)

        def log_message(self, *_):   # no request log, so no trace of who asked what
            pass

    return ThreadingHTTPServer((host, port), Handler)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(prog="python -m sybil_sieve.api")
    ap.add_argument("--port", type=int, default=8090)
    ap.add_argument("--host", default="127.0.0.1", help="keep the default and put a TLS proxy in front")
    ap.add_argument("--webhook", help="https address that gets the totals of every finished scan")
    a = ap.parse_args()
    print(f"listening on http://{a.host}:{a.port}", flush=True)
    server(a.port, Quota(os.environ.get("SIEVE_KEYS", "")), a.webhook, a.host).serve_forever()
