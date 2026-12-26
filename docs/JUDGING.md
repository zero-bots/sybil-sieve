# Sybil Sieve against the judging criteria

2026 Bittensor Global Hackathon (HackQuest), Track 1. Each criterion below points to evidence you can run or read.
Every number in this file comes from a file in `results/` or from a command listed here.

| Criterion | Weight | Where to look |
|---|---|---|
| Incentive design | 30 | [Incentive design](#incentive-design-30) |
| Technical implementation | 25 | [Technical implementation](#technical-implementation-25) |
| Market and use case | 15 | [Market](#market-and-use-case-15), [GTM.md](GTM.md) |
| Fit with Bittensor | 10 | [Bittensor fit](#fit-with-bittensor-10) |
| Scalability | 10 | [Scalability](#scalability-10) |
| Go-to-market | 10 | [GTM.md](GTM.md) |

## Incentive design (30)

- **What is rewarded:** skill on wallets whose label the miner can't see. Each batch has 40% planted wallets
  (scored now), 40% delayed-label wallets (scored 3 rounds later, against the answer frozen when it was given)
  and 20% filler (never scored). On the wire all three look the same. See [DESIGN.md](DESIGN.md).
- **Earlier rule: clone farms can't beat the leader.** Rewards decayed by rank (`0.5**rank`). Any number of miners that are
  all worse than the leader can never out-earn it together. This is property-tested on 200 random populations
  (`tests/test_reward.py`). In the 40-round local run (23 Dec 2026), the baseline and 2 exact copies were detected in 40/40 rounds and shared 0.233, while the best honest model earned 0.717 ([SUMMARY](../results/rank-decay-old-rule/SUMMARY.md)).
- **Update, 26 Dec 2026: noisy clones no longer pay.** The validator now pays each miner for what it adds to a
  combined answer ([DESIGN.md](DESIGN.md) 4b). Farms of 2 to 19 clones raised their operator's share of emission by
  at most 0.014 on average and 0.132 in the worst single run over 12 simulated runs ([CONTRIBUTION.md](../results/CONTRIBUTION.md), [AGREEMENT.md](../results/AGREEMENT.md)). The price is that one model that
  covers all others takes nearly everything: in the rerun local run `graph` earns 0.96 ([SUMMARY.md](../results/SUMMARY.md)).
  The points below describe the earlier rule ([its run](../results/rank-decay-old-rule/SUMMARY.md)).
- **Someone else copying the leader** (same file): three new hotkeys, or an older weak miner, get at most 0.001 of the emission on average.
  A brand-new leader copied from its first round is still exposed: the established copier takes 0.84 (exact) or 0.15 (noisy).
- **Known weaknesses of the earlier rule, stated openly.** Copies with added noise (sd ≥ 0.1) slip past copy detection. Such a farm
  earned 1.79× what the copied miner earns alone, though still less than the leader.
  - We tested leave-one-out ensemble scoring as a fix (`sim/loo.py`, [LOO.md](../results/LOO.md), same seeds).
    **It does not fix this.** The farm still earns 1.8–5.8× the copied miner alone at every strength tried, and
    it takes reward from honest second-tier models: at full strength slot_only drops to 0. We kept
    rank decay until the contribution payout replaced it.
  - The same run found a second weakness: copies of the *leader* cut the leader's reward, because a copy group
    split one reward evenly. **Fixed (23 Dec 2026):** a copy group's reward now goes to the member with the best
    skill history from rounds when it was not in any copy group (the registration block only breaks ties).
    We compared three rules on the same 20 seeds ([COPY_PRIORITY.md](../results/COPY_PRIORITY.md), mean reward
    per round after copying starts):

    | Scenario | even split (old) | earliest registration | best history (shipped) |
    |---|---|---|---|
    | A: 3 later hotkeys copy the leader exactly: leader / each copier | 0.200 / 0.200 | 0.801 / 0 | **0.801 / 0** |
    | A, copies with noise sd 0.1: leader | 0.438 | 0.801 | **0.801** |
    | B: an older weak hotkey copies a newer leader exactly: leader / copier | 0.401 / 0.401 | 0 / 0.802 | **0.802 / 0** |
    | B, noise sd 0.1: leader / copier | 0.641 / 0.396 | 0.480 / 0.557 | **0.802 / 0.235** |
    | Honest miners, no copying: graph / baseline / slot_only | 0.844 / 0.393 / 0.124 | same | **same** |

    "Earliest registration" fails B: an old weak hotkey would take a new leader's whole reward.
  - **Still open (scenario D):** a brand-new leader with no history, copied from its very first round by an
    established miner. Then the established miner is paid (exact copy: 0.841 to the copier, 0 to the leader;
    sd 0.1: 0.502 / 0.584). This needs the leader's answers from round one.
  - **How would a copier get the answers at all?** Answers go privately to the validator over signed HTTP, and
    miners only answer hotkeys with a validator permit. Live copying therefore needs one of these: the same
    operator running both hotkeys (a sybil, where even split and rank decay already cap the gain), a leaked
    model, or a proxy the leader runs for someone else. Published round files are not such a leak. They come
    out after the round is scored, and every round uses fresh addresses from a fresh seed, so last round's
    answers say nothing about this round's wallets. They do show a miner's past behaviour, which someone could
    imitate over time. An imitation is a different model, though, and earns only what its own skill earns.
  - Round files record which payout rule produced them (`payout`). Files from before this change replay with
    the even split, so `verify_rounds.py` still matches them exactly.
- **Cheap attacks score zero:** constant, all-bot, inverted and timed-out miners get exactly 0; random gets
  0 too (SUMMARY.md).

## Technical implementation (25)

- **Runs on a real chain.** A local subtensor (3 authorities, fast-runtime) runs the subnet with 1 validator
  and 3 miners. The validator's `set_weights` is read back from chain storage and matches what it sent:
  `results/localnet_proof.json`. Steps: [LOCALNET.md](LOCALNET.md).
- **Anyone can recompute the weights.** With `--rounds-dir`, the validator publishes each round's revealed seed
  and every miner answer. `python scripts/verify_rounds.py` rebuilds every challenge, replays scoring from an
  empty state, and checks each published weight vector. It needs no chain access and no secrets.
- **Current SDK.** Built on bittensor 11.3.11 (no Axon/Dendrite): its own pydantic protocol over
  `bittensor.http_auth` signed HTTP, with the `ServeAxon` and `SetWeights` intents. Unregistered callers are
  refused by miners.
- **Is the test fair?** Nothing but behaviour gives a farm away, and companies and clubs are planted as honest look-alikes
  ([FAIRNESS.md](../results/FAIRNESS.md)).
- **Tests:** `pytest` (50 tests: reward math, wallet scanner, seed chain and private names, start-up entry, contribution payout, copy-group payout, challenge generation, transport, empty rounds, BNB labeller), plus 10 browser-side tests that check the website's model and scoring give the same numbers as the Python code (`node --test tests/js/parity.test.mjs`).
- **Locked questions, private names.** The validator publishes the end of a hash chain first and reveals one link per round
  (`sybil_sieve/seeds.py`). Each miner sees the same wallets under its own names and order (`sybil_sieve/alias.py`).
  The on-chain commitment call (`--commit-seeds`) has not run on a live chain yet.

## Market and use case (15)

Airdrops, points programs, quests and launchpads pay per wallet, and farms answer with scripted wallets. Today
teams buy closed, one-off sybil reviews. Sybil Sieve makes it an open, continuously re-trained market with a
per-query score. Details in [GTM.md](GTM.md).

## Fit with Bittensor (10)

- The task has hidden, verifiable ground truth (planted farms plus labels that mature later), which is what
  Yuma consensus needs to rank miners honestly.
- Miners compete on models, not on hardware.
- The subnet faces the same threat it sells protection against: its clone-farm defence guards its own emission.

## Scalability (10)

- Validator work per round is linear in batch size × miners. The 40-round, 11-miner local run shipped 51,910
  transactions in 280.5 s on one machine ([SUMMARY](../results/SUMMARY.md)).
- Challenges are generated from a seed, so many validators can run independent batches with no shared state.
- Published round files make auditing cheap: one replay checks a validator's whole history.

## What is not done yet (by the final, 19 Jan 2027)

- A testnet NetUID: the subnet is scripted (`scripts/testnet_up.sh`) and waiting for test TAO.
- Leader copying is fixed except scenario D.
- Real data: on Hop's published sybil list (30,000 Arbitrum wallets) the shipped graph miner reaches a mean AUC of
  0.798 ([HOP.md](../results/hop/HOP.md)). A BNB Chain track is still open, with labels from what wallets did later. Named wallets are never called bots.

## Prior work, disclosed

Sybil Sieve's first commit is 15 Dec 2026 (`git log --reverse`). It reuses no code from other projects. It is
built by the ZeroBots developer, who also runs ZeroBots, a human-verification product on BNB Chain. The idea
of sybil detection comes from that work. No ZeroBots code or user data is in this repository.
