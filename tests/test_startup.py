"""The payout by contribution at the start of a run, when no miner has been admitted yet."""
from sybil_sieve import baseline
from sybil_sieve.challenge import build_challenge
from sybil_sieve.validator_core import ValidatorCore


def test_clones_do_not_enter_together_with_the_leader():
    core = ValidatorCore()
    names = ["graph", "baseline", "copy1", "copy2", "slot"]
    kw = {"graph": dict(two_hop=True), "slot": dict(only="SAME_SLOT")}
    for r in range(8):
        ch = build_challenge("start", r)
        core.step(ch, names, [dict(predictions=baseline.predict(ch.addresses, ch.txs, **kw.get(n, {}))[0]) for n in names])
        w = core.weights(names)
        assert w[1:].sum() < 0.01, (r, w)
    assert w[0] > 0.99
