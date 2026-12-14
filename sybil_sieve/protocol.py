"""Wire protocol. Bittensor v11 dropped Synapse/Axon/Dendrite, so the subnet owns its
request/response schema (pydantic) and signs every request with bittensor.http_auth.

    POST /label   body = LabelRequest   ->   LabelResponse
"""
from __future__ import annotations

import math

import numpy as np
from pydantic import BaseModel, Field

PROTOCOL_VERSION = 1
ROUTE = "/label"
MAX_WALLETS = 1024
MAX_TXS = 50_000


class Tx(BaseModel):
    slot: int
    src: str
    dst: str
    amount: float
    program: str
    action: str


class LabelRequest(BaseModel):
    version: int = PROTOCOL_VERSION
    round: int
    addresses: list[str] = Field(max_length=MAX_WALLETS)
    txs: list[Tx] = Field(max_length=MAX_TXS)   # evidence pack: every tx touching the batch


class LabelResponse(BaseModel):
    predictions: dict[str, float]               # wallet -> P(bot)
    reasons: dict[str, str] = {}                # wallet -> reason code (shown to API customers)
    model: str = ""                             # free-form miner self-description


def to_vector(addresses: list[str], resp: dict | None) -> np.ndarray | None:
    """Trust boundary: turn a miner's raw JSON into a probability vector, or None if malformed.
    Missing wallets or values outside [0,1] invalidate the whole answer (no partial credit games)."""
    if not isinstance(resp, dict):
        return None
    try:
        preds = LabelResponse.model_validate(resp).predictions
    except Exception:
        return None
    out = np.empty(len(addresses))
    for i, a in enumerate(addresses):
        v = preds.get(a)
        if v is None or not isinstance(v, (int, float)) or math.isnan(v) or not 0.0 <= v <= 1.0:
            return None
        out[i] = v
    return out
