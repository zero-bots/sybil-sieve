"""Validator-side challenge building and the delayed-label book.

Each round the validator builds a batch from a fresh world (seeded by a validator-private
secret, so addresses never repeat and cannot be memorised). Every wallet in the batch gets
a hidden status the miner cannot see:
    planted  - synthetic, label known now, scored this round
    delayed  - label is revealed only DELAY rounds later (models wallets that rules catch later)
    filler   - never scored; only used for copy detection
All three look identical on the wire.
"""
from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass, field

import numpy as np

from .generator import make_world

PLANTED, DELAYED, FILLER = 0, 1, 2
MIX = (0.4, 0.4, 0.2)
DELAY = 3


@dataclass
class Challenge:
    round: int
    addresses: list[str]
    txs: list[dict]
    labels: np.ndarray       # hidden from miners
    status: np.ndarray       # hidden from miners
    kind: list[str]          # hidden; for charts only


def build_challenge(secret: str, rnd: int, batch_size: int = 160, difficulty: float = 0.4, version: int = 2) -> Challenge:
    seed = int(hashlib.sha256(f"{secret}:{rnd}".encode()).hexdigest()[:12], 16)
    rng = random.Random(seed)
    world = make_world(seed, n_humans=batch_size, n_clusters=max(3, batch_size // 25),
                       n_human_groups=max(2, batch_size // 40), difficulty=difficulty, version=version)
    # whole clusters go in together: real customers ask about a claimant list, not one wallet
    wallets = list(world.labels)
    rng.shuffle(wallets)
    by_cluster: dict[str, list[str]] = {}
    for w in wallets:
        by_cluster.setdefault(world.cluster.get(w, w), []).append(w)
    chosen: list[str] = []
    for members in by_cluster.values():
        if len(chosen) + len(members) <= batch_size:
            chosen.extend(members)
    rng.shuffle(chosen)
    status = np.array(rng.choices([PLANTED, DELAYED, FILLER], weights=MIX, k=len(chosen)))
    return Challenge(
        round=rnd,
        addresses=chosen,
        txs=world.txs_for(set(chosen)),
        labels=np.array([world.labels[w] for w in chosen]),
        status=status,
        kind=[world.kind[w] for w in chosen],
    )


def next_difficulty(now: float, leader_skill: list[float], low: float = 0.75, high: float = 0.93, step: float = 0.05, wait: int = 10) -> float:
    """Harder farms once the best miner has them solved, easier ones when nobody can learn. Looks at the last `wait` rounds."""
    if len(leader_skill) < wait:
        return now
    mean = float(np.mean(leader_skill[-wait:]))
    return round(min(1.0, max(0.1, now + step * ((mean > high) - (mean < low)))), 3)


@dataclass
class LabelBook:
    """Holds miner answers on delayed wallets until their labels mature."""
    pending: list[dict] = field(default_factory=list)

    def hold(self, ch: Challenge, preds: np.ndarray, valid: np.ndarray, hotkeys: list[str], reg_blocks=None):
        idx = np.where(ch.status == DELAYED)[0]
        self.pending.append(dict(reveal=ch.round + DELAY, preds=preds[:, idx].copy(), valid=valid.copy(),
                                 y=ch.labels[idx].copy(), hotkeys=list(hotkeys),
                                 reg_blocks=list(reg_blocks) if reg_blocks is not None else None))

    def mature(self, rnd: int) -> list[dict]:
        ready = [p for p in self.pending if p["reveal"] <= rnd]
        self.pending = [p for p in self.pending if p["reveal"] > rnd]
        return ready
