"""Chain-agnostic validator logic, shared by neurons/validator.py (testnet) and sim/run_local.py.
Same code path in both, so the local run is evidence for what the testnet validator does."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from . import reward
from .challenge import PLANTED, Challenge, LabelBook
from .protocol import to_vector

ALPHA = 0.1


class ValidatorCore:
    def __init__(self, alpha: float = ALPHA):
        self.alpha = alpha
        self.scores: dict[str, float] = {}      # keyed by hotkey: a uid re-registered by someone else starts at 0
        self.book = LabelBook()

    def _apply(self, hotkeys: list[str], rewards: np.ndarray):
        for hk, r in zip(hotkeys, rewards):
            self.scores[hk] = float(reward.ema(np.array(self.scores.get(hk, 0.0)), np.array(r), self.alpha))

    def step(self, ch: Challenge, hotkeys: list[str], answers: list[dict | None]) -> dict:
        vecs = [to_vector(ch.addresses, a) for a in answers]
        valid = np.array([v is not None for v in vecs], dtype=bool)  # dtype: an empty round must stay boolean
        preds = np.vstack([v if v is not None else np.full(len(ch.addresses), 0.5) for v in vecs]) \
            if vecs else np.zeros((0, len(ch.addresses)))
        idx = np.where(ch.status == PLANTED)[0]
        now = reward.score_batch(preds, valid, idx, ch.labels[idx])
        # copy detection uses every wallet, including filler the miner can't tell apart
        self._apply(hotkeys, now["reward"])
        self.book.hold(ch, preds, valid, hotkeys)
        matured = []
        for p in self.book.mature(ch.round):
            out = reward.score_batch(p["preds"], p["valid"], np.arange(len(p["y"])), p["y"])
            self._apply(p["hotkeys"], out["reward"])
            matured.append(out)
        return dict(valid=valid, now=now, matured=matured, preds=preds)

    def weights(self, hotkeys: list[str]) -> np.ndarray:
        return reward.to_weights(np.array([self.scores.get(hk, 0.0) for hk in hotkeys]))

    def save(self, path: Path):
        path.write_text(json.dumps({"scores": self.scores}))

    def load(self, path: Path):
        if path.exists():
            self.scores = json.loads(path.read_text()).get("scores", {})
