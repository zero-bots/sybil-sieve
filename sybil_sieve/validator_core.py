"""Chain-agnostic validator logic, shared by neurons/validator.py (testnet) and sim/run_local.py.
Same code path in both, so the local run is evidence for what the testnet validator does."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from . import reward
from .challenge import PLANTED, Challenge, LabelBook
from .contribution import Contribution
from .protocol import to_vector

ALPHA = 0.1
UNPROVEN = 0.2   # contribution payout: a miner seen n times is ordered by history - UNPROVEN / sqrt(n)


class ValidatorCore:
    def __init__(self, alpha: float = ALPHA, payout: str = "contribution"):
        self.alpha = alpha
        # "contribution": paid for what a miner adds (see contribution.py). Older round files replay with
        # "record" (rank decay, copy group paid to its best history) or "even" (copy group splits evenly).
        self.payout = payout
        self.contribution = Contribution()
        self.scores: dict[str, float] = {}      # keyed by hotkey: a uid re-registered by someone else starts at 0
        self.book = LabelBook()
        self.seen: dict[str, int] = {}          # number of rounds behind each history value
        self.history: dict[str, float] = {}     # skill EMA from rounds where the miner was NOT in a copy group

    def _apply(self, hotkeys: list[str], rewards: np.ndarray):
        for hk, r in zip(hotkeys, rewards):
            self.scores[hk] = float(reward.ema(np.array(self.scores.get(hk, 0.0)), np.array(r), self.alpha))

    def _priority(self, hotkeys: list[str], reg_blocks: list[int] | None) -> list[tuple] | None:
        if self.payout == "even":
            return None
        own = {hk: self.history.get(hk, 0.0) for hk in hotkeys}
        if self.payout == "contribution":  # so a newcomer's lucky first round can't put it ahead of a proven miner
            own = {hk: h - UNPROVEN / max(1, self.seen.get(hk, 0)) ** 0.5 for hk, h in own.items()}
        return [(round(own[hk], 9), -(reg_blocks[i] if reg_blocks else 0)) for i, hk in enumerate(hotkeys)]

    def _remember(self, hotkeys: list[str], out: dict, valid: np.ndarray):
        grouped = {i for g in out["copy_groups"] for i in g}
        for i, hk in enumerate(hotkeys):
            if valid[i] and i not in grouped:  # frozen while copying or being copied
                self.seen[hk] = self.seen.get(hk, 0) + 1
                prev = self.history.get(hk)
                self.history[hk] = float(out["skill"][i]) if prev is None else self.alpha * float(out["skill"][i]) + (1 - self.alpha) * prev

    def _score(self, hotkeys, preds, valid, idx, y, reg_blocks) -> dict:
        priority = self._priority(hotkeys, reg_blocks)
        out = reward.score_batch(preds, valid, idx, y, priority)
        if self.payout == "contribution":
            out["reward"] = self.contribution.score(hotkeys, preds[:, idx], valid, y, out["skill"], priority)
        return out

    def step(self, ch: Challenge, hotkeys: list[str], answers: list[dict | None], reg_blocks: list[int] | None = None) -> dict:
        vecs = [to_vector(ch.addresses, a) for a in answers]
        valid = np.array([v is not None for v in vecs], dtype=bool)  # dtype: an empty round must stay boolean
        preds = np.vstack([v if v is not None else np.full(len(ch.addresses), 0.5) for v in vecs]) \
            if vecs else np.zeros((0, len(ch.addresses)))
        idx = np.where(ch.status == PLANTED)[0]
        now = self._score(hotkeys, preds, valid, idx, ch.labels[idx], reg_blocks)
        self._remember(hotkeys, now, valid)
        # copy detection uses every wallet, including filler the miner can't tell apart
        self._apply(hotkeys, now["reward"])
        self.book.hold(ch, preds, valid, hotkeys, reg_blocks)
        matured = []
        for p in self.book.mature(ch.round):
            out = self._score(p["hotkeys"], p["preds"], p["valid"], np.arange(len(p["y"])), p["y"], p.get("reg_blocks"))
            self._apply(p["hotkeys"], out["reward"])
            matured.append(out)
        return dict(valid=valid, now=now, matured=matured, preds=preds)

    def weights(self, hotkeys: list[str]) -> np.ndarray:
        return reward.to_weights(np.array([self.scores.get(hk, 0.0) for hk in hotkeys]))

    def save(self, path: Path):
        path.write_text(json.dumps({"scores": self.scores, "history": self.history, "seen": self.seen,
                                    "contribution": self.contribution.dump()}))

    def load(self, path: Path):
        if path.exists():
            d = json.loads(path.read_text())
            self.scores, self.history = d.get("scores", {}), d.get("history", {})
            self.seen = d.get("seen", {})
            self.contribution.restore(d.get("contribution", {}))
