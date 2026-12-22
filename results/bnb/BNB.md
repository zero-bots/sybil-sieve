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

AUC 0.5 is a coin flip. **The shipped heuristics did worse than a coin flip on all three windows.** Wallets they
score as farm-like (same funder, similar amounts, same timing) were *less* likely to sweep to a shared collector
later. Our guess is that on real chains those signals mostly catch exchange withdrawal batches, which look
uniform but are many separate people. We have not checked this guess.

What this means for the subnet:

- Real data is much harder than the synthetic farms. The baseline that wins the local run would earn nothing
  here, so there is real room for miners to compete.
- The delayed label itself needs review before it pays anyone: one collector rule over ~1 hour of later blocks
  is a weak proxy. Next steps are longer horizons (an archive RPC), more label rules, and known farm lists.
- The three windows are minutes apart, so their horizons overlap; they are not independent samples.

## Privacy

Only the aggregate numbers above are published. The raw pull (real addresses) and the pseudonymised challenge
(addresses replaced by a keyed hash, key never saved) stay on the machine that ran the script, in `data/bnb/`
(gitignored), because exact amounts and block numbers could be matched back to real addresses. No wallet is
named or judged anywhere in this repository.

## Limits

The free RPC serves only about the last 10,000 blocks of logs and rate-limits batches, so the horizon is short
(7,500 blocks). Set `BSC_RPC` to an archive endpoint to use longer windows.
