"""A private copy of the batch for every miner.

Wallet addresses are renamed and their order is shuffled with a key only the validator holds, so an answer pasted
from another miner names wallets this miner was never asked about and is rejected. Amounts, slots and programs are
unchanged, so a determined copier can still match wallets by behaviour. Paying by contribution handles that case.
"""
from __future__ import annotations

import hashlib
import random


def view(addresses: list[str], txs: list[dict], key: str, hotkey: str) -> tuple[list[str], list[dict], dict[str, str]]:
    """Returns (addresses, txs, back), where back maps this miner's names to the real ones."""
    public = {t["program"] for t in txs}
    named = set(addresses) | {t[k] for t in txs for k in ("src", "dst") if not t[k].startswith("cex_") and t[k] not in public}
    name = {a: hashlib.sha256(f"{key}:{hotkey}:{a}".encode()).hexdigest()[:44] for a in named}
    out = [name[a] for a in addresses]
    random.Random(f"{key}:{hotkey}").shuffle(out)
    moved = [dict(t, src=name.get(t["src"], t["src"]), dst=name.get(t["dst"], t["dst"])) for t in txs]
    return out, moved, {name[a]: a for a in addresses}


def restore(answer, back: dict[str, str]):
    """Translate an answer back to real addresses. Unknown names are dropped, so a pasted answer ends up incomplete
    and to_vector() rejects it. Anything malformed is passed through for to_vector() to reject."""
    if not isinstance(answer, dict):
        return answer
    out = dict(answer)
    for field in ("predictions", "reasons"):
        if isinstance(answer.get(field), dict):
            out[field] = {back[a]: v for a, v in answer[field].items() if a in back}
    return out
