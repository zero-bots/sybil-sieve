import numpy as np

from sybil_sieve import alias, baseline
from sybil_sieve.challenge import build_challenge
from sybil_sieve.protocol import to_vector
from sybil_sieve.seeds import SeedChain, check, seed_for


def test_seed_chain_checks_out_and_any_swap_is_caught():
    c = SeedChain(length=20)
    links = [c.link(r) for r in range(10)]
    assert check(c.anchor, links)
    assert not check(c.anchor, links[:4] + links[5:])                       # a skipped round
    assert not check(c.anchor, [*links[:4], SeedChain(20).link(4), *links[5:]])   # a swapped round
    assert not check(SeedChain(20).anchor, links)
    assert c.link(3) != c.anchor and seed_for(c.link(3), "0xa") != seed_for(c.link(3), "0xb")


def test_every_miner_sees_its_own_names_and_gets_the_same_score():
    ch = build_challenge("alias", 0)
    a1, t1, b1 = alias.view(ch.addresses, ch.txs, "key", "miner1")
    a2, t2, b2 = alias.view(ch.addresses, ch.txs, "key", "miner2")
    assert not set(a1) & set(a2) and not set(a1) & set(ch.addresses)
    assert [b1[x] for x in a1] != ch.addresses                              # order says nothing either
    for two_hop in (False, True):
        real = to_vector(ch.addresses, dict(predictions=baseline.predict(ch.addresses, ch.txs, two_hop)[0]))
        for names, txs, back in ((a1, t1, b1), (a2, t2, b2)):
            p, r = baseline.predict(names, txs, two_hop)
            assert np.array_equal(real, to_vector(ch.addresses, alias.restore(dict(predictions=p, reasons=r), back)))


def test_pasted_answer_is_rejected():
    ch = build_challenge("alias", 1)
    a1, t1, _ = alias.view(ch.addresses, ch.txs, "key", "miner1")
    _, _, b2 = alias.view(ch.addresses, ch.txs, "key", "copier")
    stolen = dict(predictions=baseline.predict(a1, t1)[0])
    assert to_vector(ch.addresses, alias.restore(stolen, b2)) is None
    assert alias.restore(None, b2) is None and alias.restore({"predictions": 3}, b2) == {"predictions": 3}
