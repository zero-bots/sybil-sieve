"""Synthetic wallet world: humans, hard-negative human groups, and planted sybil clusters.

Every wallet gets a ground-truth label (1 = bot/sybil, 0 = human). The validator
uses this to build challenges; miners only ever see addresses + transactions.

Sybil patterns modelled (the three that real airdrop farms leave behind):
  * funding trees   - one funder splits near-equal amounts to many fresh wallets
  * identical action sequences - every child runs the same program/action script
  * same-slot activity - children act in the same (or adjacent) slots
Difficulty adds jitter, decoy actions, multi-hop funding and CEX-routed funding,
so the easy signals stop working and miners have to combine weak ones.
"""
from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass, field

PROGRAMS = ["jupiter", "raydium", "orca", "marinade", "tensor", "magiceden", "kamino",
            "drift", "wormhole", "jito", "meteora", "phoenix"]
ACTIONS = ["swap", "stake", "unstake", "mint", "bridge", "lp_add", "lp_remove", "claim",
           "list", "buy", "vote", "transfer"]
CEX = ["cex_binance_hot", "cex_coinbase_hot", "cex_okx_hot", "cex_bybit_hot"]


def addr(rng: random.Random) -> str:
    """A fresh base58-looking address (not a real key; only needs to be unique)."""
    return hashlib.sha256(rng.getrandbits(128).to_bytes(16, "big")).hexdigest()[:44]


@dataclass
class World:
    labels: dict[str, int] = field(default_factory=dict)       # wallet -> 1 bot / 0 human
    kind: dict[str, str] = field(default_factory=dict)         # wallet -> generator kind (for charts)
    cluster: dict[str, str] = field(default_factory=dict)      # wallet -> cluster id (bots + human groups)
    txs: list[dict] = field(default_factory=list)              # {slot, src, dst, amount, program, action}

    def txs_for(self, wallets: set[str]) -> list[dict]:
        return [t for t in self.txs if t["src"] in wallets or t["dst"] in wallets]


def _human(world: World, rng: random.Random, w: str, start: int, span: int, funder: str | None = None,
           pay: tuple[int, float] | None = None):
    world.labels[w] = 0
    world.kind.setdefault(w, "human")
    src = funder or rng.choice(CEX)
    slot, amount = pay or (start + rng.randrange(span // 4), round(rng.lognormvariate(0, 1.2), 3))
    world.txs.append(dict(slot=slot, src=src, dst=w, amount=amount,
                          program="system", action="transfer"))
    for _ in range(rng.randint(3, 14)):
        slot += rng.randint(50, span // 4)
        world.txs.append(dict(slot=slot, src=w, dst=rng.choice(PROGRAMS), amount=round(rng.lognormvariate(-1, 1.5), 4),
                              program=rng.choice(PROGRAMS), action=rng.choice(ACTIONS)))


def _sybil_cluster(world: World, rng: random.Random, cid: str, size: int, start: int, difficulty: float):
    """One farm. difficulty in [0,1]: 0 = textbook farm, 1 = careful farm."""
    root = addr(rng)
    world.txs.append(dict(slot=start, src=rng.choice(CEX), dst=root, amount=round(size * 2.0, 3),
                          program="system", action="transfer"))
    script = [(rng.choice(PROGRAMS), rng.choice(ACTIONS)) for _ in range(rng.randint(3, 7))]
    multi_hop = rng.random() < difficulty
    cex_routed = rng.random() < difficulty * 0.5
    base_amt = round(rng.uniform(0.05, 0.5), 3)
    act_slot = start + rng.randint(200, 2000)
    hops = [addr(rng) for _ in range(rng.randint(2, 4))] if multi_hop else [root]
    for h in hops:
        if h != root:
            world.txs.append(dict(slot=start + 1, src=root, dst=h, amount=round(size * 0.6, 3),
                                  program="system", action="transfer"))
    for _ in range(size):
        w = addr(rng)
        world.labels[w] = 1
        world.kind[w] = "sybil"
        world.cluster[w] = cid
        funder = rng.choice(CEX) if cex_routed and rng.random() < 0.5 else rng.choice(hops)
        jitter = max(1, int(difficulty * 400))
        world.txs.append(dict(slot=start + 2 + rng.randrange(jitter // 4 + 1), src=funder, dst=w,
                              amount=round(base_amt * (1 + rng.uniform(-difficulty, difficulty) * 0.3), 4),
                              program="system", action="transfer"))
        slot = act_slot + rng.randrange(jitter // 10 + 1)
        for prog, act in script:
            if rng.random() < difficulty * 0.25:  # decoy action inserted
                world.txs.append(dict(slot=slot, src=w, dst=rng.choice(PROGRAMS), amount=round(rng.uniform(0.001, 0.05), 4),
                                      program=rng.choice(PROGRAMS), action=rng.choice(ACTIONS)))
            slot += 1 + rng.randrange(jitter // 20 + 1)
            world.txs.append(dict(slot=slot, src=w, dst=prog, amount=round(base_amt * 0.5, 4), program=prog, action=act))
        if rng.random() > difficulty * 0.5:  # sweep back to collector
            world.txs.append(dict(slot=slot + 5, src=w, dst=root, amount=round(base_amt * 0.4, 4),
                                  program="system", action="transfer"))


def _human_group(world: World, rng: random.Random, gid: str, size: int, start: int, span: int, spread: int):
    """Hard negative: a family/team funded by one wallet, but acting independently."""
    parent = addr(rng)
    world.txs.append(dict(slot=start, src=rng.choice(CEX), dst=parent, amount=10.0, program="system", action="transfer"))
    for _ in range(size):
        w = addr(rng)
        world.kind[w] = "human_group"
        world.cluster[w] = gid
        _human(world, rng, w, start + rng.randint(1, spread), span, funder=parent)


def _company(world: World, rng: random.Random, gid: str, size: int, start: int, span: int):
    """Hard negative: a payroll wallet pays everyone the same amount in the same minute. They spend it independently."""
    payer, pay, day = addr(rng), round(rng.uniform(0.2, 3), 3), start + rng.randrange(span // 4)
    for _ in range(size):
        w = addr(rng)
        world.kind[w], world.cluster[w] = "company", gid
        _human(world, rng, w, day, span, funder=payer, pay=(day + rng.randrange(6), pay))


def _club(world: World, rng: random.Random, gid: str, size: int, start: int, span: int):
    """Hard negative: strangers follow one public guide. Same steps, own money, own time, and they do other things too."""
    guide = [(rng.choice(PROGRAMS), rng.choice(ACTIONS)) for _ in range(rng.randint(3, 6))]
    for _ in range(size):
        w = addr(rng)
        world.kind[w], world.cluster[w] = "club", gid
        begin = start + rng.randrange(span // 4)
        world.labels[w] = 0
        world.txs.append(dict(slot=begin, src=rng.choice(CEX), dst=w, amount=round(rng.lognormvariate(0, 1.2), 3), program="system", action="transfer"))
        slot = begin
        for prog, act in guide + [(rng.choice(PROGRAMS), rng.choice(ACTIONS)) for _ in range(rng.randint(0, 3))]:
            slot += rng.randint(20, span // 20)
            world.txs.append(dict(slot=slot, src=w, dst=prog, amount=round(rng.lognormvariate(-1, 1.5), 4), program=prog, action=act))


def make_world(seed: int, n_humans: int = 300, n_clusters: int = 12, cluster_size=(5, 25),
               n_human_groups: int = 8, difficulty: float = 0.4, span: int = 20_000,
               version: int = 2) -> World:
    """Version 1 made the round files published before 27 Dec 2026, and is kept so they can still be checked. Its farms started
    earlier than people did, which gave them away. Version 2 starts everyone at the same time and adds two kinds of honest group
    that look much like a farm: companies and clubs."""
    rng = random.Random(seed)
    world = World()
    for _ in range(n_humans):
        _human(world, rng, addr(rng), rng.randrange(span), span)
    for g in range(n_human_groups):
        size, start = rng.randint(3, 6), rng.randrange(span)
        _human_group(world, rng, f"hg{seed}-{g}", size, start, span, spread=span // 2 if version == 1 else 1)
    for c in range(n_clusters):
        d = min(1.0, max(0.0, rng.gauss(difficulty, 0.2)))
        size, start = rng.randint(*cluster_size), rng.randrange(span)
        _sybil_cluster(world, rng, f"sy{seed}-{c}", size, start + (rng.randrange(span // 4) if version > 1 else 0), d)
    if version > 1:
        for g in range(n_human_groups):
            (_company if g % 2 else _club)(world, rng, f"la{seed}-{g}", rng.randint(5, 15), rng.randrange(span), span)
    world.txs.sort(key=lambda t: t["slot"])
    return world
