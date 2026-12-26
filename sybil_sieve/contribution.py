"""Contribution scoring: pay miners for what they add to the combined answer.

Rank decay pays a miner for its place, so a farm of noisy clones collects several places. Here the
validator builds one combined answer and shares out its skill:

    combine   logistic regression on the miners' log-odds, fitted on EARLIER labelled batches only and
              tested on this one. v(S) = skill of the combined answer of the set S
    admit     walk through the miners by skill history (best first; registration block breaks ties). A miner
              joins when its gain v(S + i) - v(S), averaged over recent batches, is large enough and clearly
              above chance (a t-test), so a clone does not get in on lucky batches. Miners are let in for the first
              time one per batch, and everyone still waiting then starts proving itself again, because its earlier
              gains were measured without the newcomer. Otherwise clones all enter with the leader at the start
    split     v(admitted) is divided by Shapley value: the average improvement over every joining order.
              Two equally good, different models earn about the same whoever comes first
    calibrate each share is multiplied by min(1, own skill / own skill after recalibration), which keeps
              the incentive to answer with honest probabilities

Together all miners are paid at most v(admitted), however many hotkeys they use. A clone, exact or with any
kind of noise, knows nothing about the labels that its source does not. Its expected gain is zero, so it is
not admitted and does not dilute its source.
"""
from __future__ import annotations

from itertools import combinations
from math import comb

import numpy as np

from . import reward as R

WINDOW = 20      # labelled batches kept for fitting the combination
RIDGE = 1.0      # pulls every miner's weight to 0 unless the data supports it
ADMIT = 0.004    # average gain needed before a miner is paid...
ADMIT_T = 4.0    # ...and how many standard errors it must be above 0, over at least MIN_BATCHES batches
MIN_BATCHES = 6
HARM = 0.02      # an admitted miner that lowers the combined answer by more than this sits out the batch
MAX_PAID = 8     # exact Shapley needs 2**n fits


def logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, R.EPS, 1 - R.EPS)
    return np.log(p / (1 - p))


def _predict(w: np.ndarray, X: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-np.clip(X @ w[:-1] + w[-1], -30, 30)))


def fit(X: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Ridge logistic regression by Newton's method. Returns weights with the intercept last."""
    A = np.c_[X, np.ones(len(X))]
    D = np.eye(A.shape[1]) * RIDGE
    D[-1, -1] = 1e-3
    w = np.zeros(A.shape[1])
    for _ in range(25):
        q = 1 / (1 + np.exp(-np.clip(A @ w, -30, 30)))
        step = np.linalg.solve((A * (q * (1 - q))[:, None]).T @ A + D, A.T @ (y - q) - D @ w)
        w = w + step
        if np.abs(step).max() < 1e-8:
            break
    return w


class Contribution:
    """Keeps the labelled batches and each hotkey's recent gains."""

    def __init__(self):
        self.batches: list[dict] = []        # {"y": labels, "x": {hotkey: log-odds}}
        self.gain: dict[str, list[float]] = {}   # recent gains per hotkey, newest last
        self.entered: list[str] = []         # hotkeys that have been admitted at least once

    def _admit(self, hk: str) -> bool:
        g = self.gain[hk]
        if len(g) < MIN_BATCHES:
            return False
        return np.mean(g) > ADMIT and np.mean(g) > ADMIT_T * np.std(g, ddof=1) / len(g) ** 0.5

    def _column(self, hk: str) -> np.ndarray:
        # a batch the miner missed says nothing: log-odds 0
        return np.concatenate([b["x"].get(hk, np.zeros(len(b["y"]))) for b in self.batches])

    def score(self, hotkeys: list[str], preds: np.ndarray, valid: np.ndarray, y: np.ndarray,
              skill: np.ndarray, priority: list[tuple]) -> np.ndarray:
        pay = np.zeros(len(hotkeys))
        if len(y) == 0:
            return pay
        X = logit(preds)
        y = np.asarray(y, dtype=float)
        past_y = np.concatenate([b["y"] for b in self.batches]) if self.batches else np.zeros(0)
        if 0 < past_y.sum() < len(past_y):   # the combination needs both classes to fit on
            cols: dict[int, np.ndarray] = {}

            def value(members) -> float:
                if not members:
                    return 0.0
                w = fit(np.stack([cols[k] for k in members], axis=1), past_y)
                return round(R.skill(_predict(w, X[list(members)].T), y), 9)

            paid, best, newcomer = [], 0.0, None
            for i in sorted(np.where(valid)[0].tolist(), key=lambda i: priority[i], reverse=True):
                hk, col = hotkeys[i], self._column(hotkeys[i])
                if not col.any():
                    continue                 # no labelled answers yet, nothing to fit on
                cols[i] = col
                v = value([*paid, i])
                self.gain[hk] = [*self.gain.get(hk, []), round(v - best, 9)][-WINDOW:]
                if self._admit(hk) and v - best > -HARM and len(paid) < MAX_PAID and (hk in self.entered or newcomer is None):
                    if hk not in self.entered:
                        newcomer = hk
                    paid.append(i)
                    best = v
            if newcomer:
                self.entered.append(newcomer)
                self.gain = {hk: g for hk, g in self.gain.items() if hk in self.entered}
            share = np.clip(self._shapley(paid, value), 0, None)
            if share.sum() > 0:
                share *= min(1.0, best / share.sum())   # clipping must not pay out more than the total
            for i, s in zip(paid, share):
                own = value([i])
                pay[i] = round(float(s) * min(1.0, skill[i] / own if own > 0 else 0.0), 9)
        self.batches.append(dict(y=y, x={hk: X[i] for i, hk in enumerate(hotkeys) if valid[i]}))
        self.batches = self.batches[-WINDOW:]
        return pay

    @staticmethod
    def _shapley(members: list[int], value) -> np.ndarray:
        n = len(members)
        v = {s: value(s) for k in range(n + 1) for s in combinations(members, k)}
        out = np.zeros(n)
        for a, i in enumerate(members):
            for s in v:
                if i not in s:
                    joined = tuple(m for m in members if m in s or m == i)
                    out[a] += (v[joined] - v[s]) / (n * comb(n - 1, len(s)))
        return out

    def dump(self) -> dict:
        return dict(gain=self.gain, entered=self.entered, batches=[dict(y=b["y"].tolist(), x={k: v.tolist() for k, v in b["x"].items()})
                                             for b in self.batches])

    def restore(self, d: dict):
        self.gain = d.get("gain", {})
        self.entered = d.get("entered", [])
        self.batches = [dict(y=np.array(b["y"]), x={k: np.array(v) for k, v in b["x"].items()}) for b in d.get("batches", [])]
