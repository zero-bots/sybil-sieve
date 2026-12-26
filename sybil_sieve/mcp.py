"""An MCP server, so an AI assistant can answer "are there farms in this list?". It reads local files and has no network access.

    {"mcpServers": {"sieve": {"command": "python", "args": ["-m", "sybil_sieve.mcp"]}}}
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from sybil_sieve import scan

NOTE = "A score is a reason to look and not proof. On 30,000 real Hop wallets the 50% line caught 74.9% of removed wallets and wrongly flagged 20.3% of kept ones."
FILES = {"type": "array", "items": {"type": "string"}, "description": "Paths of CSV exports with from, to and timestamp columns"}
TOOLS = [
    dict(name="scan_wallets", description="Find wallets that look like they share one owner in transaction exports. Returns totals and the highest scores.",
         inputSchema=dict(type="object", required=["files"], properties=dict(
             files=FILES, wallets=dict(type="array", items=dict(type="string"), description="Only score these wallets"),
             exchanges=dict(type="array", items=dict(type="string"), description="Payers that are an exchange or bridge"),
             threshold=dict(type="number", default=0.5), top=dict(type="integer", default=20)))),
    dict(name="explain_wallet", description="Score one wallet against the others in the exports and say what it shares with them.",
         inputSchema=dict(type="object", required=["files", "wallet"], properties=dict(files=FILES, wallet=dict(type="string")))),
]
WHY = {"FUNDING_TREE": "its first payment came from the same payer, with a similar amount, as other wallets", "SAME_SCRIPT": "it took the same steps in apps as other wallets",
       "SAME_SLOT": "it started within seconds of other wallets", "HUMAN_DIVERSE": "it has little in common with the other wallets"}


def call(name: str, a: dict) -> dict:
    texts = [Path(f).read_text() for f in a["files"]]
    if name == "scan_wallets":
        rep = scan.report(texts, a.get("wallets"), a.get("exchanges") or (), a.get("threshold", 0.5))
        return dict(rep, results=rep["results"][:a.get("top", 20)], note=NOTE)
    if name == "explain_wallet":
        me = scan.norm(a["wallet"])
        row = next((r for r in scan.report(texts)["results"] if r["wallet"] == me), None)
        if not row:
            raise ValueError("This wallet used no app in these files.")
        return dict(row, why=WHY[row["clue"]], note=NOTE)
    raise ValueError(f"Unknown tool: {name}")


def handle(m: dict) -> dict | None:
    if "id" not in m:
        return None
    ok = lambda r: dict(jsonrpc="2.0", id=m["id"], result=r)
    method, p = m.get("method"), m.get("params") or {}
    if method == "initialize":
        return ok(dict(protocolVersion=p.get("protocolVersion", "2025-06-18"), capabilities=dict(tools={}), serverInfo=dict(name="sieve", version="1.0.0")))
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok(dict(tools=TOOLS))
    if method == "tools/call":
        try:
            res = call(p.get("name"), p.get("arguments") or {})
            return ok(dict(content=[dict(type="text", text=json.dumps(res))], structuredContent=res))
        except (OSError, ValueError, KeyError, TypeError) as e:
            return ok(dict(content=[dict(type="text", text=f"Could not do that: {e}")], isError=True))
    return dict(jsonrpc="2.0", id=m["id"], error=dict(code=-32601, message="Method not found"))


def main() -> None:
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            out = handle(json.loads(line))
        except (ValueError, AttributeError, TypeError):
            out = dict(jsonrpc="2.0", id=None, error=dict(code=-32700, message="Parse error"))
        if out:
            print(json.dumps(out), flush=True)


if __name__ == "__main__":
    main()
