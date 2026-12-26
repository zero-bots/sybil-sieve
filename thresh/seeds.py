"""Round seeds a validator can't choose and anyone can check.

Before the first round the validator draws one secret and hashes it N times. The last hash, the anchor, is
published (on chain with --commit-seeds, and in every round file). Round r then uses link r, and
sha256(link r) must equal link r-1, so the whole sequence is fixed by the anchor. Each seed also mixes in a
block hash that did not exist when the anchor was published, so the validator can't pick a sequence of easy rounds
for a friend. After a round its link is published; the links of later rounds stay secret.

What this doesn't stop: the validator knows its own next link, so it could still leak a round to a miner.
"""
from __future__ import annotations

import hashlib
import secrets


def _h(x: str) -> str:
    return hashlib.sha256(x.encode()).hexdigest()


class SeedChain:
    def __init__(self, length: int = 4096, root: str | None = None):
        self.root = root or secrets.token_hex(32)
        links = [_h(self.root)]
        for _ in range(length):
            links.append(_h(links[-1]))
        self.links = links[::-1]          # links[0] is the anchor, links[r + 1] belongs to round r

    @property
    def anchor(self) -> str:
        return self.links[0]

    def link(self, rnd: int) -> str:
        return self.links[rnd + 1]


def seed_for(link: str, block_hash: str) -> str:
    return _h(f"{link}:{block_hash}")


def check(anchor: str, links: list[str]) -> bool:
    """links: the published links of rounds 0..n-1, in order."""
    prev = anchor
    for link in links:
        if _h(link) != prev:
            return False
        prev = link
    return True
