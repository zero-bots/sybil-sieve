"""Tells you when a miner, a validator's file or the API stops answering, and when it is back.

    python -m sybil_sieve.uptime miner=203.0.113.5:8091 api=https://example.org/health --webhook https://...
    python -m sybil_sieve.uptime api=https://example.org/health --log uptime.jsonl      # one line per check, for a status page

host:port only checks that something accepts a connection. A web address must answer with status 200.
"""
from __future__ import annotations

import argparse
import json
import socket
import time
import urllib.request

MISSES = 2   # one lost packet is not an outage


def up(target: str, timeout: float = 8) -> bool:
    try:
        if target.startswith(("http://", "https://")):
            with urllib.request.urlopen(target, timeout=timeout) as r:
                return r.status == 200
        host, port = target.rsplit(":", 1)
        socket.create_connection((host.strip("[]"), int(port)), timeout).close()
        return True
    except (OSError, ValueError):
        return False


class Watch:
    def __init__(self, targets: dict[str, str], tell, probe=up):
        self.targets, self.tell, self.probe = targets, tell, probe
        self.missed, self.down = {n: 0 for n in targets}, set()

    def check(self) -> dict[str, bool]:
        res = {n: self.probe(t) for n, t in self.targets.items()}
        for n, ok in res.items():
            self.missed[n] = 0 if ok else self.missed[n] + 1
            if ok and n in self.down:
                self.down.discard(n)
                self.tell(f"{n} is answering again.")
            elif self.missed[n] == MISSES:
                self.down.add(n)
                self.tell(f"{n} stopped answering.")
        return res


def main():
    ap = argparse.ArgumentParser(prog="python -m sybil_sieve.uptime")
    ap.add_argument("targets", nargs="+", help="name=host:port or name=https://address")
    ap.add_argument("--every", type=float, default=60, help="seconds between checks")
    ap.add_argument("--webhook", help='gets {"text": message}, which Slack and many other tools accept')
    ap.add_argument("--log", help="append every check to this file")
    a = ap.parse_args()
    if any("=" not in t for t in a.targets):
        ap.error("write each target as name=address")

    def tell(msg: str):
        print(msg, flush=True)
        if a.webhook:
            try:
                urllib.request.urlopen(urllib.request.Request(a.webhook, json.dumps(dict(text=msg, content=msg)).encode(), {"Content-Type": "application/json"}), timeout=10).close()
            except OSError as e:
                print(f"webhook failed: {e}", flush=True)

    w = Watch(dict(t.split("=", 1) for t in a.targets), tell)
    while True:
        res = w.check()
        if a.log:
            with open(a.log, "a") as f:
                f.write(json.dumps(dict(time=int(time.time()), **res)) + "\n")
        time.sleep(a.every)


if __name__ == "__main__":
    main()
