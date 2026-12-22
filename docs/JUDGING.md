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
- **Clone farms can't beat the leader.** Rewards decay by rank (`0.5**rank`). Any number of miners that are
  all worse than the leader can never out-earn it together. This is property-tested on 200 random populations
  (`tests/test_reward.py`). In the 40-round local run, the baseline and 2 exact copies were detected in
  40/40 rounds and shared 0.383, while the best honest model earned 0.566 ([SUMMARY](../results/SUMMARY.md)).
- **Known weaknesses, stated openly.** Copies with added noise (sd ≥ 0.1) slip past copy detection. Such a farm
  earned 1.79× what the copied miner earns alone, though still less than the leader.
  - We tested leave-one-out ensemble scoring as a fix (`sim/loo.py`, [LOO.md](../results/LOO.md), same seeds).
    **It does not fix this.** The farm still earns 1.8–5.8× the copied miner alone at every strength tried, and
    it takes reward from honest second-tier models: at full strength slot_only drops to 0. We are keeping the
    current scoring.
  - The same run found a second weakness: 3 exact or lightly noised copies of the *leader* cut the leader's reward
    from 0.78 to 0.20 (exact) or 0.38 (sd 0.1), because a copy group splits one reward evenly. Copying a leader
    live needs its answers inside the round, so it means collusion or a leaked model.
  - Tested next (quick run, same seeds, not yet in the validator): inside a copy group, pay the earliest-registered
    hotkey instead of splitting evenly. This keeps the leader at 0.80 when copied, at every noise level, and an
    exact-clone farm at 1.00× the original. Noisy farms still earn 1.82×. Next: detect noisy copies from errors
    they share over many rounds, not one.
- **Cheap attacks score zero:** constant, all-bot, inverted and timed-out miners get exactly 0; random gets
  0.0003 (same table).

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
- **Tests:** `pytest` (21 tests: reward math, challenge generation, transport, empty rounds).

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

- Validator work per round is linear in batch size × miners. The 40-round, 11-miner local run shipped 53,637
  transactions in 280.7 s on one machine ([SUMMARY](../results/SUMMARY.md)).
- Challenges are generated from a seed, so many validators can run independent batches with no shared state.
- Published round files make auditing cheap: one replay checks a validator's whole history.

## What is not done yet (by the final, 19 Jan 2027)

- A testnet NetUID: the subnet is scripted (`scripts/testnet_up.sh`) and waiting for test TAO.
- A fix for noisy clones and leader copying: leave-one-out was tested and did not work (see above). Time-priority payment inside copy groups is next.
- A real BNB Chain data track, with labels from what wallets did later. Named wallets are never called bots.

## Prior work, disclosed

Sybil Sieve's first commit is 15 Dec 2026 (`git log --reverse`). It reuses no code from other projects. It is
built by the ZeroBots developer, who also runs ZeroBots, a human-verification product on BNB Chain. The idea
of sybil detection comes from that work. No ZeroBots code or user data is in this repository.
