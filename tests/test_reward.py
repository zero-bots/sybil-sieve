import numpy as np
import pytest

from sybil_sieve import reward as R

Y = np.array([1, 1, 1, 0, 0, 0, 0, 0])


def test_auc_perfect_inverted_constant():
    p = Y * 0.9 + 0.05
    assert R.auc(p, Y) == 1.0
    assert R.auc(1 - p, Y) == 0.0
    assert R.auc(np.full(8, 0.5), Y) == 0.5


def test_auc_ties_and_one_class():
    assert R.auc(np.array([0.7, 0.7]), np.array([1, 0])) == 0.5
    assert R.auc(np.array([0.2, 0.9]), np.array([1, 1])) == 0.5


def test_skill_zero_for_uninformed():
    assert R.skill(np.full(8, 0.5), Y) == pytest.approx(0.0)
    assert R.skill(np.full(8, 0.99), Y) == 0.0
    assert R.skill(1 - (Y * 0.98 + 0.01), Y) == 0.0


def test_skill_perfect_and_ordering():
    perfect = Y * 0.98 + 0.01
    assert R.skill(perfect, Y) > 0.97
    hedged = Y * 0.4 + 0.3
    assert 0 < R.skill(hedged, Y) < R.skill(perfect, Y)


def test_confident_mistake_costs_more_than_hedged_one():
    base = Y * 0.9 + 0.05
    confident_wrong, hedged_wrong = base.copy(), base.copy()
    confident_wrong[3] = 0.99
    hedged_wrong[3] = 0.6
    assert R.skill(confident_wrong, Y) < R.skill(hedged_wrong, Y)


def test_copies_share_one_reward():
    good = Y * 0.9 + 0.05
    preds = np.vstack([good, good, good + 0.001, np.full(8, 0.5)])
    valid = np.ones(4, bool)
    out = R.score_batch(preds, valid, np.arange(8), Y)
    assert out["copy_groups"] == [[0, 1, 2]]
    assert out["reward"][:3].sum() == pytest.approx(out["sharp"][:3].max())


def test_invalid_miner_gets_zero_and_is_not_a_copy():
    good = Y * 0.9 + 0.05
    preds = np.vstack([good, good])
    out = R.score_batch(preds, np.array([True, False]), np.arange(8), Y)
    assert out["reward"][1] == 0 and out["copy_groups"] == []
    assert out["reward"][0] == pytest.approx(out["raw"][0])  # best valid miner: sharpening factor 1


def test_unique_catch_bonus():
    # miner 0 catches bot 0 that nobody else catches, otherwise both identical-ish
    a = Y * 0.8 + 0.1
    b = a.copy(); b[0] = 0.3
    a[5] = 0.12  # keep them apart enough not to be copies
    out = R.score_batch(np.vstack([a, b]), np.ones(2, bool), np.arange(8), Y)
    assert out["unique"][0] > out["unique"][1]


def test_no_labels_means_no_reward():
    out = R.score_batch(np.random.rand(3, 8), np.ones(3, bool), np.array([], int), np.array([]))
    assert not out["reward"].any()


def test_ema_and_weights():
    s = R.ema(np.zeros(3), np.array([1.0, 0.0, 0.5]), alpha=0.5)
    assert list(s) == [0.5, 0.0, 0.25]
    w = R.to_weights(s)
    assert w.sum() == pytest.approx(1.0) and w[1] == 0
    assert not R.to_weights(np.zeros(3)).any()
    assert R.to_weights(np.array([np.nan, 1.0]))[1] == 1.0


def test_noisy_clone_is_flagged_but_distinct_model_is_not():
    rng = np.random.default_rng(1)
    a = rng.random(200)
    assert R.is_copy(a, np.clip(a + rng.normal(0, 0.03, 200), 0, 1))
    assert not R.is_copy(a, rng.random(200))
    assert not R.is_copy(np.full(5, 0.2), np.full(5, 0.9))


def test_rank_decay():
    raw = np.array([0.9, 0.8, 0.8, 0.0])
    s = R.sharpen(raw, np.ones(4, bool))
    assert list(s) == pytest.approx([0.9, 0.4, 0.4, 0.0])  # ties share a rank
    assert not R.sharpen(raw, np.zeros(4, bool)).any()
    assert R.sharpen(raw, np.array([False, True, True, True]))[1] == pytest.approx(0.8)


def test_no_farm_of_weaker_miners_outearns_the_leader():
    rng = np.random.default_rng(3)
    for _ in range(200):
        n = rng.integers(2, 40)
        raw = rng.random(n)
        s = R.sharpen(raw, np.ones(n, bool))
        lead = raw.argmax()
        assert s.sum() - s[lead] < s[lead] + 1e-12


def test_round_with_no_miners_does_not_crash():
    from sybil_sieve.challenge import build_challenge
    from sybil_sieve.validator_core import ValidatorCore
    ch = build_challenge("seed", 0, batch_size=40, difficulty=0.4)
    out = ValidatorCore().step(ch, [], [])
    assert len(out["valid"]) == 0
