"""Miner strategies. `baseline` and `graph` are honest models; the rest are the
behaviours the incentive design must NOT reward (used in the local run as adversaries)."""
from __future__ import annotations

import random

from . import baseline


def honest(two_hop: bool, crowd: bool = False):
    def f(addresses, txs):
        return baseline.predict(addresses, txs, two_hop=two_hop, crowd=crowd)
    return f


def noisy(addresses, txs):
    p, r = baseline.predict(addresses, txs)
    rng = random.Random(hash(tuple(addresses[:3])))
    return {a: round(min(1.0, max(0.0, v + rng.gauss(0, 0.25))), 4) for a, v in p.items()}, r


def slot_only(addresses, txs):
    return baseline.predict(addresses, txs, only="SAME_SLOT")


def rand(addresses, txs):
    return {a: round(random.random(), 4) for a in addresses}, {}


def constant(addresses, txs):
    return {a: 0.5 for a in addresses}, {}


def always_bot(addresses, txs):
    return {a: 0.99 for a in addresses}, {}


def inverted(addresses, txs):
    p, r = baseline.predict(addresses, txs)
    return {a: round(1 - v, 4) for a, v in p.items()}, r


STRATEGIES = {
    "crowd": honest(True, True),  # graph, with the same-moment clue measured against how busy that moment was
    "graph": honest(True),       # baseline + 2-hop funding roots + fuzzy script match
    "baseline": honest(False),   # the public reference miner
    "noisy": noisy,
    "slot_only": slot_only,
    "random": rand,
    "constant": constant,
    "always_bot": always_bot,
    "inverted": inverted,
}
