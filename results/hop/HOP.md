# Real-data check against a published sybil list (Hop airdrop, Arbitrum)

The BNB check failed because its label was wrong ([BNB.md](../bnb/BNB.md)). This check uses labels made by someone
else: the wallets Hop removed from its 2022 airdrop as sybils, and the wallets that kept their user airdrop. Script:
[`scripts/hop_track.py`](../../scripts/hop_track.py). All numbers: [`summary.json`](summary.json).

The miners ran exactly as shipped. Nothing was tuned on this data, and all 60 batches are reported.

## Result

30,000 wallets in 60 batches of 500, 26.1% of them on Hop's sybil list, 393,395 transactions. AUC 0.5 is a coin flip.

| miner | mean AUC | lowest batch | highest batch | batches above 0.5 | flagged, sybil list | flagged, kept airdrop |
|---|---|---|---|---|---|---|
| graph | **0.798** | 0.427 | 0.985 | 59/60 | 74.9% | 20.3% |
| baseline | 0.705 | 0.451 | 0.965 | 59/60 | 37.9% | 5.9% |
| script only | 0.669 | 0.498 | 0.964 | 59/60 | 30.4% | 5.2% |
| funding only | 0.556 | 0.467 | 0.779 | 46/60 | 6.2% | 0.4% |
| same slot only | 0.543 | 0.429 | 0.882 | 44/60 | 0.8% | 0.0% |
| reference: few transactions | 0.670 | 0.508 | 0.904 | 60/60 | | |

"Flagged" means P(bot) of 0.5 or more.

- **The ranking carries over to real wallets, and the better synthetic model is also the better real one.** That is what
  the subnet needs: skill on planted farms has to predict skill on real ones.
- **It is not good enough to exclude wallets by itself.** The graph miner flags one in five wallets that kept
  their airdrop. Some of those may be farms Hop missed, but we can't tell.
- **Skill is much lower than on synthetic farms** (graph 0.47 here, 0.93 in the local run). The generator is too easy.
- Counting transactions alone reaches 0.670, so part of the signal is simply that farm wallets do little.

## Limits

- Hop's labels are decisions, not proof. They came mostly from transfers that connect wallets across several
  chains, plus reports. Our strongest signal here is the repeated script, not funding, so the two are not the same
  test, but they are not fully independent either.
- One airdrop, one chain, 2021 to 2022. Bridge payouts are internal calls and are missing from the evidence, which
  weakens the funding signal.
- Batches are cut by the time of the first transaction, without using labels.

## Privacy

Only totals are published here. No wallet is named, and the downloaded data stays in `data/hop/` (gitignored).

Sources: [Hop airdrop repository](https://github.com/hop-protocol/hop-airdrop) at commit 9551fce, and the
[AWS public blockchain dataset](https://registry.opendata.aws/aws-public-blockchain/) (Arbitrum transactions).
