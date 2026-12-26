# Thresh: subnet proposal

*2026 Bittensor Global Hackathon (HackQuest). Built by the ZeroBots developer (zerobots.network, contact@zerobots.network).*

## Problem and use case

Airdrops, quest platforms, launchpads and DAO votes all pay per wallet, and farms
answer with hundreds of scripted wallets each. Today every project hires the same
few closed vendors or writes its own heuristics after the fact. The result is
expensive and slow, and farms learn the rules quickly. What the market lacks is a
**bot score that keeps improving as farms adapt**.

That is an open competition with a moving target and verifiable ground truth,
which is exactly what a Bittensor subnet is good at.

## Architecture

```
  validator                                         miners (any model)
  ---------                                         ------------------
  secret seed + block -> challenge                  
   (planted farms, delayed-label wallets,  ---- signed POST /label (btauth/1) --->  features / graph model
    filler; evidence pack of all txs)      <--- {P(bot), reason code} per wallet ---
  score: AUC + log-loss skill, unique catches,
  paid by contribution, EMA per hotkey
  delayed labels mature after 3 rounds -> scored
  every 5 rounds: bt.SetWeights  ------------------> chain / Yuma consensus -> emission
```

## Miner and validator responsibilities

- **Miners** label every wallet in a batch with a calibrated `P(bot)` and a reason
  code. Any method is allowed: graph clustering, sequence similarity, ML models,
  or private data. The open `baseline` and `graph` miners are reference points.
- **Validators** keep the challenge secret private and plant ground truth. They
  hold answers on delayed wallets until labels mature, score, and set weights.
  They will also serve the customer API (roadmap).

## Incentive and reward mechanism

Accurate, calibrated answers are paid. Uninformed answers earn exactly 0. A model
earns for what it adds, so clones of it gain little (1.4 points on average at most, 13.2 in the worst run). Full
math and attack table: [DESIGN.md](DESIGN.md).

## Scoring methodology

The skill score is `0.6 * (2*AUC - 1) + 0.4 * (1 - LogLoss/ln2)` on labelled
wallets. Answers are judged against two kinds of truth: planted labels, scored
immediately, and delayed labels, scored after 3 rounds. A 15% unique-catch bonus
is added for the history used to order miners. Rewards are the share each miner adds to one combined answer
([DESIGN.md](DESIGN.md) 4b). Everything is unit-tested in `tests/`.

## Expected users and ecosystem value

- **Users**: airdrop and points programs, quest platforms (ZeroBots itself is a
  human-verification product), launchpads, DAO voting, and Bittensor subnets that
  need to filter sybil participants.
- **Value to Bittensor**: a revenue-facing subnet with outside paying demand
  (per-query bot scores), not only internal emission. Its labelled dataset of farm
  patterns grows every round. The subnet also eats its own cooking: the same
  clone-farm defence protects its own emission.

## Roadmap

| Stage | What | Status |
|---|---|---|
| Local | Signed-HTTP run with 11 miners (honest and adversarial), charts | done ([results](../results/SUMMARY.md)) |
| Testnet | Subnet created, 1 validator and 3 miners, weights on chain | scripted (`scripts/testnet_up.sh`); needs test TAO, see [TESTNET.md](TESTNET.md) |
| v2 data | Real BNB Chain evidence packs (first check: `results/bnb/BNB.md`); delayed labels from post-hoc rules; planted farms executed on testnet | started |
| v2 scoring | Contribution payout, so noisy clone farms do not pay (`results/CONTRIBUTION.md`) | done |
| v3 product | Bot-score API sold to airdrop, quest and launchpad teams; consented verified-human labels | planned |
