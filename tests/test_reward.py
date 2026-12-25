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


def _copy_round(core, hotkeys, regs, rows, y):
    from sybil_sieve.challenge import Challenge  # noqa: F401
    return R.score_batch(np.vstack(rows), np.ones(len(rows), bool), np.arange(len(y)), y, core._priority(hotkeys, regs))


def test_copy_group_pays_the_member_with_history_not_the_older_hotkey():
    from sybil_sieve.validator_core import ValidatorCore
    rng = np.random.default_rng(1)
    y = (rng.random(300) < 0.4).astype(float)
    good = np.clip(y * 0.9 + 0.05 + rng.normal(0, 0.05, 300), 0, 1)
    weak = np.clip(0.5 + (y - 0.5) * 0.3 + rng.normal(0, 0.2, 300), 0, 1)
    core = ValidatorCore()
    core.history = {"leader": R.skill(good, y), "old_weak": R.skill(weak, y)}
    # the weak miner registered first (block 1), then copies the later leader (block 9)
    out = _copy_round(core, ["old_weak", "leader"], [1, 9], [good.copy(), good.copy()], y)
    assert out["copy_groups"] and out["reward"][1] > 0 and out["reward"][0] == 0


def test_copiers_without_history_get_nothing_and_ties_split():
    from sybil_sieve.validator_core import ValidatorCore
    rng = np.random.default_rng(2)
    y = (rng.random(300) < 0.4).astype(float)
    good = np.clip(y * 0.9 + 0.05 + rng.normal(0, 0.05, 300), 0, 1)
    core = ValidatorCore()
    core.history = {"leader": R.skill(good, y)}
    out = _copy_round(core, ["leader", "c1", "c2"], [5, 6, 7], [good, good.copy(), good.copy()], y)
    assert out["reward"][0] > 0 and out["reward"][1] == out["reward"][2] == 0
    # no priority information at all: the old even split
    even = R.score_batch(np.vstack([good, good.copy()]), np.ones(2, bool), np.arange(300), y)
    assert even["reward"][0] == even["reward"][1] > 0


def test_history_is_frozen_while_in_a_copy_group():
    from sybil_sieve.validator_core import ValidatorCore
    core = ValidatorCore()
    core.history = {"a": 0.5}
    core._remember(["a", "b"], dict(copy_groups=[[0, 1]], skill=np.array([0.9, 0.9])), np.array([True, True]))
    assert core.history == {"a": 0.5}


def _contribution_world(rounds=30, n=70):
    """A strong model, a different weaker one, and labels, for `rounds` batches."""
    rng = np.random.default_rng(5)
    for _ in range(rounds):
        y = (rng.random(n) < 0.5).astype(float)
        a = np.clip(0.5 + (y - 0.5) * 0.5 + rng.normal(0, 0.25, n), 0.02, 0.98)
        b = np.clip(0.5 + (y - 0.5) * 0.4 + rng.normal(0, 0.25, n), 0.02, 0.98)
        yield y, a, b


def _run_contribution(rows, rounds=30, history=None):
    from sybil_sieve.validator_core import ValidatorCore
    rng, core, total = np.random.default_rng(6), ValidatorCore(), None
    core.history = dict(history or {})
    for y, a, b in _contribution_world(rounds):
        P = np.vstack([f(a, b, rng) for _, f in rows])
        hks, ok = [h for h, _ in rows], np.ones(len(rows), bool)
        out = core._score(hks, P, ok, np.arange(len(y)), y, list(range(len(rows))))
        core._remember(hks, out, ok)
        total = out["reward"] if total is None else total + out["reward"]
        assert out["reward"].sum() <= 1 + 1e-9 and (out["reward"] >= 0).all()
    return dict(zip(hks, total)), core


def _noisy(sd):
    return lambda a, b, rng: np.clip(a + rng.normal(0, sd, len(a)), 0, 1)


def test_contribution_pays_different_models_but_not_noisy_clones():
    honest = [("a", lambda a, b, r: a), ("b", lambda a, b, r: b)]
    alone, _ = _run_contribution(honest)
    assert alone["a"] > 0 and alone["b"] > 0
    farm, _ = _run_contribution(honest + [(f"c{k}", _noisy(0.15)) for k in range(6)])
    # whoever runs "a" gains nothing by adding six noisy clones of it
    assert farm["a"] + sum(farm[f"c{k}"] for k in range(6)) < 1.02 * alone["a"]
    assert farm["b"] == pytest.approx(alone["b"], rel=0.05)


def test_contribution_keeps_paying_a_leader_copied_by_an_older_hotkey():
    got, _ = _run_contribution([("old", _noisy(0.1)), ("leader", lambda a, b, r: a)], history={"leader": 0.6, "old": 0.1})
    assert got["leader"] > 0 and got["old"] < 0.05 * got["leader"]


def test_contribution_ignores_uninformed_answers():
    got, _ = _run_contribution([("a", lambda a, b, r: a), ("const", lambda a, b, r: np.full(len(a), 0.5)),
                                ("rand", lambda a, b, r: r.random(len(a)))])
    assert got["const"] == 0 and got["rand"] < 0.02 * got["a"]


def test_validator_state_survives_a_restart(tmp_path):
    from sybil_sieve.validator_core import ValidatorCore
    _, core = _run_contribution([("a", lambda a, b, r: a), ("b", lambda a, b, r: b)], rounds=12)
    core.save(tmp_path / "s.json")
    back = ValidatorCore()
    back.load(tmp_path / "s.json")
    y, a, b = next(iter(_contribution_world(1)))
    args = (["a", "b"], np.vstack([a, b]), np.ones(2, bool), np.arange(len(y)), y, [0, 1])
    assert core._score(*args)["reward"].tolist() == back._score(*args)["reward"].tolist()


def test_newcomer_does_not_start_ahead_of_a_proven_miner():
    from sybil_sieve.validator_core import ValidatorCore
    core, both = ValidatorCore(), np.array([True, True])
    for _ in range(20):
        core._remember(["proven"], dict(copy_groups=[], skill=np.array([0.8])), both[:1])
    core._remember(["proven", "new"], dict(copy_groups=[], skill=np.array([0.8, 0.95])), both)
    proven, new = core._priority(["proven", "new"], None)
    assert core.history["new"] > core.history["proven"] and new < proven
