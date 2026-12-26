"""Scoring: turns miner predictions + (possibly delayed) ground truth into rewards.

Per miner, per scored batch:
    skill   = 0.6 * auc_skill + 0.4 * logloss_skill        (both 0 for an uninformed miner)
    unique  = mean over true bots the miner caught of (1 - share of miners that caught it)
    raw     = (1 - UNIQUE_W) * skill + UNIQUE_W * unique * skill   # unique only pays if you are also accurate
Then:
    rank decay: reward = raw * DECAY ** rank, rank = number of valid miners with a strictly higher raw.
             With DECAY = 0.5 the factors of ranks 1, 2, 3... sum to < 1, so ANY number of miners that are
             all worse than the leader can never collectively out-earn the leader (clone farms included).
    copy clusters: miners whose answers are near-identical (corr > COPY_CORR or mean abs diff
             < COPY_TOL) share ONE reward, so N exact clones earn what one miner earns. With a priority key
             the whole reward goes to the member with the best skill history from rounds when it was not in
             a copy group (registration block breaks ties); a copier with no history of its own gets nothing.
"""
from __future__ import annotations

import math

import numpy as np

EPS = 0.01          # predictions clipped to [EPS, 1-EPS] so one confident miss costs ~4.6 nats, not infinity
UNIQUE_W = 0.15
COPY_TOL = 0.02     # mean abs difference below which two miners are treated as copies
COPY_CORR = 0.98    # ...or Pearson correlation above which (independent honest models measured 0.89-0.95)
DECAY = 0.5         # winner-takes-most rank decay (must be <= 0.5 for the clone-farm bound)
CATCH_T = 0.5


def auc(p: np.ndarray, y: np.ndarray) -> float:
    """Mann-Whitney AUC with tie handling. 0.5 when one class is missing."""
    pos, neg = p[y == 1], p[y == 0]
    if len(pos) == 0 or len(neg) == 0:
        return 0.5
    order = np.argsort(np.concatenate([pos, neg]), kind="mergesort")
    allv = np.concatenate([pos, neg])[order]
    ranks = np.empty(len(allv))
    i = 0
    while i < len(allv):  # average ranks over ties
        j = i
        while j + 1 < len(allv) and allv[j + 1] == allv[i]:
            j += 1
        ranks[i:j + 1] = (i + j) / 2 + 1
        i = j + 1
    r = np.empty(len(allv))
    r[order] = ranks
    return float((r[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def logloss(p: np.ndarray, y: np.ndarray) -> float:
    p = np.clip(p, EPS, 1 - EPS)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def skill(p: np.ndarray, y: np.ndarray) -> float:
    """0 for constant/random/inverted answers, 1 for perfect confident answers."""
    auc_skill = max(0.0, 2 * auc(p, y) - 1)
    ll_skill = max(0.0, 1 - logloss(p, y) / math.log(2))
    return 0.6 * auc_skill + 0.4 * ll_skill


def is_copy(a: np.ndarray, b: np.ndarray) -> bool:
    if np.mean(np.abs(a - b)) < COPY_TOL:
        return True
    if a.std() == 0 or b.std() == 0:
        return False
    return float(np.corrcoef(a, b)[0, 1]) > COPY_CORR


def sharpen(raw: np.ndarray, valid: np.ndarray) -> np.ndarray:
    """Rank-decayed reward. Tied miners share a rank (exact clones are then split by copy_groups)."""
    v = np.where(valid, raw, -np.inf)
    rank = np.array([(v > x).sum() for x in v])
    return np.where(valid & (raw > 0), raw * DECAY ** rank, 0.0)


def copy_groups(preds: np.ndarray, valid: np.ndarray) -> list[list[int]]:
    """Group miners (rows) whose answers over ALL batch wallets (scored or not) are near-identical."""
    n = len(preds)
    parent = list(range(n))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for a in range(n):
        for b in range(a + 1, n):
            if valid[a] and valid[b] and is_copy(preds[a], preds[b]):
                parent[find(b)] = find(a)
    groups: dict[int, list[int]] = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)
    return list(groups.values())


def group_payee(g: list[int], priority) -> list[int]:
    """Members of a copy group that get its reward: the best (history, -registration_block), or all if tied."""
    if priority is None:
        return list(g)
    best = max(priority[i] for i in g)
    return [i for i in g if priority[i] == best]


def score_batch(preds: np.ndarray, valid: np.ndarray, labelled_idx: np.ndarray, y: np.ndarray,
                priority: list | None = None) -> dict:
    """
    priority:     optional per-miner sort key (skill history, -registration block). A copy group's reward
                  then goes to its best-keyed member instead of being split evenly (see sim/copy_priority.py)
    preds:        (miners, wallets) bot-probabilities; rows of invalid miners are ignored
    valid:        (miners,) bool - responded on time with a well-formed answer
    labelled_idx: indices of wallets whose label is known *now* (planted, or delayed label that matured)
    y:            labels for labelled_idx
    Returns dict with per-miner arrays: skill, unique, raw, reward, and the copy groups.
    """
    m = len(preds)
    sk = np.zeros(m)
    uq = np.zeros(m)
    if len(labelled_idx):
        P = preds[:, labelled_idx]
        for i in range(m):
            if valid[i]:
                sk[i] = skill(P[i], y)
        bots = np.where(y == 1)[0]
        if len(bots):
            caught = (P[:, bots] >= CATCH_T) & valid[:, None]
            share = caught.sum(0) / max(1, valid.sum())
            for i in range(m):
                if valid[i] and caught[i].any():
                    uq[i] = float(np.mean(1 - share[caught[i]]))
    raw = (1 - UNIQUE_W) * sk + UNIQUE_W * uq * sk
    sharp = sharpen(raw, valid)
    groups = copy_groups(preds, valid)
    reward = sharp.copy()
    for g in groups:
        if len(g) > 1:
            payee = group_payee(g, priority)
            top = sharp[g].max()
            reward[g] = 0.0
            reward[payee] = top / len(payee)
    reward[~valid] = 0.0
    return dict(skill=sk, unique=uq, raw=raw, sharp=sharp, reward=reward, copy_groups=[g for g in groups if len(g) > 1])


def ema(prev: np.ndarray, rewards: np.ndarray, alpha: float = 0.1) -> np.ndarray:
    """Moving-average scores, as in the subnet template's update_scores."""
    return alpha * rewards + (1 - alpha) * prev


def to_weights(scores: np.ndarray) -> np.ndarray:
    s = np.clip(np.nan_to_num(scores), 0, None)
    tot = s.sum()
    return s / tot if tot > 0 else np.zeros_like(s)
