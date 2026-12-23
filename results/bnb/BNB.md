# BNB Chain data track: first real-data check

Three windows of real BNB Smart Chain USDT (BEP-20) transfers, read on 23 Dec 2026 through a free public RPC
(`bsc-rpc.publicnode.com`, reads only). Script: [`scripts/bnb_track.py`](../../scripts/bnb_track.py).
Per-window numbers: `summary_<block>.json` in this folder.

## How a window becomes a challenge

1. **Cohort.** In 120 blocks of USDT transfers, find senders that paid at least 8 different addresses. Their
   recipients that are plain accounts (no contract code) and not busy in the window form the cohort (600 wallets).
2. **Evidence (what a miner sees).** Every USDT transfer touching the cohort, from 1,500 blocks before the window
   to its end, in the subnet's transaction format.
3. **Delayed label (what the validator holds back).** Over the next 7,500 blocks, a wallet is labelled 1 if it
   sent USDT to a plain account that received from at least 5 cohort wallets: the "sweep to one collector"
   pattern of a farm. Otherwise 0.

The label describes later behaviour. It is not a claim about who owns a wallet, and some sweeps may be
ordinary (for example payments to one merchant).

## Result

| window end block | evidence txs | collectors | labelled 1 / 600 | AUC graph | AUC baseline | AUC slot_only | AUC random |
|---|---|---|---|---|---|---|---|
| 140,864,885 | 2,303 | 7 | 73 | 0.301 | 0.305 | 0.404 | 0.459 |
| 140,865,163 | 2,028 | 4 | 37 | 0.462 | 0.444 | 0.438 | 0.463 |
| 140,865,722 | 2,522 | 4 | 38 | 0.254 | 0.257 | 0.417 | 0.477 |

AUC 0.5 is a coin flip. **The shipped heuristics did worse than a coin flip on all three windows.**

## Why: dev analysis (23 Dec 2026)

Done on development windows only: the three above plus a fourth, non-overlapping one (end block 140,894,171,
358 wallets, 40 labelled 1; baseline AUC 0.389). Script: `scripts/bnb_diag.py`, aggregates in
[`dev_diag.json`](dev_diag.json). Each wallet is grouped by the first account seen paying it USDT. "Hub" means
a plain account with 100,000 or more transactions, the profile of an exchange or payment hot wallet.

| dev window | contract-funded: wallets / labelled-1 rate | hub-funded: wallets / rate | baseline mean P(bot), contract vs hub |
|---|---|---|---|
| 140,864,885 | 247 / 0.8% | 297 / 22.2% | 0.61 vs 0.29 |
| 140,865,163 | 389 / 0.0% | 179 / 12.3% | 0.66 vs 0.26 |
| 140,865,722 | 385 / 1.0% | 199 / 16.1% | 0.75 vs 0.29 |
| 140,894,171 | 162 / 3.7% | 177 / 19.2% | 0.66 vs 0.24 |

1. **Our first guess was wrong.** We guessed exchange withdrawal batches looked farm-like. They don't: wallets
   paid by hub hot wallets get *low* scores (mean 0.24-0.29), because their amounts and timing vary.
2. **What the heuristics flag is contract batch payouts.** Wallets paid through a contract (one funder, equal
   amounts, same block) get high scores (0.61-0.75). That is exactly the farm pattern the synthetic data plants.
   But those wallets almost never sweep to a collector within the horizon (0-3.7%).
3. **The label mostly marks wallets withdrawn from hubs.** Being hub-funded alone gives AUC 0.66-0.77 against
   the label. In the dev window where collectors were kept (140,894,171), 3 of the 6 collectors are hubs
   themselves and 2 are wallets that also funded the cohort. So a large share of "sweeps" are deposits back
   into large services, not a farm collecting.
4. **A stricter label does not rescue the heuristics.** Keeping only collectors that are not hubs and did not
   fund the cohort leaves 15 positives in that window (from 40), and baseline AUC moves only from 0.389 to
   0.417.

So both halves are at fault: the label measures "money returns to a big service", and the heuristics reward
"paid by a batch contract", which on BNB Chain is mostly not a farm signal within an hour. We did not flip any
score to improve the number.

## Holdout plan (fixed before scoring)

Three later windows, each starting after the previous one's horizon ends (no overlap with each other or with
dev), are pulled blind into `data/bnb/holdout/` by `bnb_track.py --holdout`, which saves without scoring. They
are scored once by `scripts/bnb_holdout.py`, which reports per window:

- AUC of graph, baseline and random against the original label (v1) and the stricter label (v2: collectors
  with fewer than 100,000 transactions that did not fund the cohort);
- AUC of the "hub-funded" flag, and the v1 label rate for contract-, hub- and plain-funded wallets.

Expected if the dev explanation holds: baseline and graph stay below 0.5 on v1; the contract-funded label rate
stays far below the hub-funded rate; the hub flag scores above 0.5. Results go below as they come out.

### Holdout results (scored once, 23 Dec 2026)

| Window end block | Wallets | v1 positives | graph v1 | baseline v1 | random v1 | hub flag v1 | Label rate: contract / hub / plain funder |
|---|---|---|---|---|---|---|---|
| 140903301 | 372 | 18 | 0.274 | 0.295 | 0.431 | 0.794 | 0% / 11.0% / 0% |
| 140912431 | 600 | 23 | 0.226 | 0.249 | 0.493 | 0.826 | 0.9% / 15.8% / 0% |
| 140921561 | 364 | 15 | 0.209 | 0.210 | 0.532 | 0.860 | 0% / 13.3% / 0% |

- All three pre-registered expectations held: graph and baseline stay below 0.5 on v1 (0.21–0.30, lower
  than on dev), the contract-funded label rate (0–0.9%) stays far below the hub-funded rate (11–16%), and the
  hub flag alone scores 0.79–0.86.
- The stricter label v2 has **no positives** in any holdout window: every "collector" (2–3 per window) either
  has 100,000+ transactions or funded the cohort itself. So v2 AUC is undefined (the script prints 0.5 as a
  placeholder; it is not a result). On these windows, every v1 positive is a wallet sending USDT back to a big
  service or to its own funder, not to an independent collector.
- Conclusion: the one-hour "sweep to a shared collector" label does not measure farming on BNB Chain USDT.
  The low AUC says the label is wrong, not that the heuristics are anti-correlated with bots. We do not flip
  the score's sign. A usable real-data label needs longer history (archive RPC) or outside ground truth, such
  as a published post-airdrop sybil list. That is the next step for the BNB track.

## Privacy

Only the aggregate numbers above are published. The raw pull (real addresses) and the pseudonymised challenge
(addresses replaced by a keyed hash, key never saved) stay on the machine that ran the script, in `data/bnb/`
(gitignored), because exact amounts and block numbers could be matched back to real addresses. No wallet is
named or judged anywhere in this repository.

## Limits

The free RPC serves only about the last 10,000 blocks of logs and rate-limits batches, so the horizon is short
(7,500 blocks). Set `BSC_RPC` to an archive endpoint to use longer windows.
