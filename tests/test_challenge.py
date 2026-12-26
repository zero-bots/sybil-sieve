import numpy as np

from sybil_sieve import baseline, reward
from sybil_sieve.challenge import DELAY, DELAYED, FILLER, PLANTED, LabelBook, build_challenge
from sybil_sieve.generator import make_world


def test_world_has_both_classes_and_patterns():
    w = make_world(1)
    ys = list(w.labels.values())
    assert 0 < sum(ys) < len(ys)
    assert {"human", "human_group", "sybil"} <= set(w.kind.values())


def test_challenge_deterministic_per_secret_and_fresh_per_round():
    a, b = build_challenge("s", 1), build_challenge("s", 1)
    assert a.addresses == b.addresses
    c = build_challenge("s", 2)
    assert not set(a.addresses) & set(c.addresses)
    assert not set(a.addresses) & set(build_challenge("other", 1).addresses)


def test_challenge_mix_and_clusters_kept_whole():
    ch = build_challenge("s", 3, batch_size=200)
    assert len(ch.addresses) <= 200
    assert {PLANTED, DELAYED, FILLER} == set(ch.status.tolist())
    assert ch.labels.sum() > 0


def test_label_book_releases_after_delay():
    ch = build_challenge("s", 5)
    book = LabelBook()
    preds = np.random.rand(2, len(ch.addresses))
    book.hold(ch, preds, np.ones(2, bool), ["a", "b"])
    assert book.mature(5 + DELAY - 1) == []
    ready = book.mature(5 + DELAY)
    assert len(ready) == 1 and ready[0]["preds"].shape[1] == (ch.status == DELAYED).sum()
    assert book.pending == []


def test_baseline_beats_random_on_held_out_rounds():
    rng = np.random.default_rng(0)
    base, rand = [], []
    for r in range(5):
        ch = build_challenge("test", r)
        p, reasons = baseline.predict(ch.addresses, ch.txs)
        base.append(reward.skill(np.array([p[a] for a in ch.addresses]), ch.labels))
        rand.append(reward.skill(rng.random(len(ch.addresses)), ch.labels))
        assert set(reasons.values()) <= set(baseline.REASONS)
    assert np.mean(base) > 0.3 > np.mean(rand)


def test_difficulty_follows_the_best_miner():
    from sybil_sieve.challenge import next_difficulty
    assert next_difficulty(0.4, [0.99] * 9) == 0.4
    assert next_difficulty(0.4, [0.1] * 5 + [0.99] * 10) == 0.45
    assert next_difficulty(0.4, [0.5] * 10) == 0.35 and next_difficulty(0.4, [0.85] * 10) == 0.4
    assert next_difficulty(1.0, [1.0] * 10) == 1.0 and next_difficulty(0.1, [0.0] * 10) == 0.1
