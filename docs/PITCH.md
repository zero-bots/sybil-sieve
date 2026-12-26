# Sybil Sieve: one-page pitch

*A Bittensor subnet that pays miners to tell bot farms from people. Built by the ZeroBots developer · contact@zerobots.network*

## The problem
Airdrops, quest platforms, launchpads and DAO votes pay per wallet. Farms answer with hundreds of scripted
wallets each. Projects either buy from a few closed vendors or write their own rules after the snapshot, and
farms learn those rules fast. What is missing is a bot score that keeps improving as farms adapt.

## The subnet
- **Validators** generate secret wallet-transaction graphs with planted farms and delayed labels, send each miner
  a signed batch, and score the answers.
- **Miners** return `P(bot)` and a reason code for every wallet, using any method.
- **Score:** 60% ranking quality (AUC) + 40% calibration (log loss). Each miner is paid for what it adds to one
  combined answer, with an EMA per hotkey. A clone adds nothing, so running more hotkeys does not raise the reward.

## Evidence (all from the repo's own output)
- Clone farms, 15 types with 2 to 19 clones, 12 simulated runs each: extra clones raised the operator's share of
  emission by at most 0.014 on average and 0.132 in the worst single run. Under our earlier rank decay the same farms gained up to 0.22 on average. (`results/CONTRIBUTION.md`, `results/AGREEMENT.md`)
- Real wallets: on Hop's published sybil list (30,000 Arbitrum wallets) the untuned graph miner reaches a mean AUC of
  0.798, above chance in 59 of 60 batches. It also flags 20.3% of wallets that kept their airdrop, so it ranks
  wallets for review and does not exclude them alone. (`results/hop/HOP.md`)
- 40-round local run over signed HTTP, 11 miners: the graph miner earns 0.96 of the weight, a miner with one different
  clue earns 0.04, and the baseline, its two copies and six weak or adversarial miners earn 0. (`results/SUMMARY.md`)
- On a hard challenge (difficulty 1.0) the graph miner keeps skill 0.775 while the baseline drops to 0.485, so
  better models stand out more as farms get harder.
- Real subtensor localnet: weights set by the validator were read back from chain storage and matched within u16
  rounding; every round file replays to the same weights. (`results/localnet_proof.json`, `scripts/verify_rounds.py`)
- Honest limit: when one model covers all the others it takes nearly everything. Miners with different signals share.
- First real-data check (BNB Chain USDT, public RPC): our simple "swept to a shared collector within an hour"
  label turned out not to measure farming. In a blind holdout the heuristics scored AUC 0.21–0.30 against it,
  while a "funded by a big exchange-like account" flag alone scored 0.79–0.86. We published that instead of
  flipping the score, then moved to labels published by someone else (Hop, above). (`results/bnb/BNB.md`)

## Who pays (go-to-market)
| Buyer | Pain | What they buy |
|---|---|---|
| Airdrop and points programs | Farms claim a large share with scripted wallets | `P(bot)` + reason per wallet before the snapshot |
| Quest platforms | Bots complete quests for rewards | Scores at claim time |
| Launchpads / IDO allowlists | One farmer, hundreds of allocations | Allowlist screening |
| DAOs | Vote buying by wallet splitting | Scores at proposal snapshot |
| Other subnets | Sybil miners and validators | Scores for their own registrants |

- **First user:** ZeroBots, a human-verification product on BNB Chain run by the same developer. Its quest and
  pass flows are where Sybil Sieve scores go first, as a second opinion.
- **Then:** BNB Chain quest and airdrop teams reached through ZeroBots channels, and Bittensor subnet owners.
- **Pricing (planned, not live):** per wallet scored, paid in TAO or alpha; revenue buys alpha, tying subnet value
  to outside demand. A free tier for small community airdrops keeps the farm-pattern dataset growing.
- **Why a subnet wins here:** farm tactics change every season. An open market where the miner who adapts first
  earns more updates faster than one vendor's retraining cycle, and every ranking can be audited from round files.

## Status and milestones
| When | What |
|---|---|
| Now | Working prototype: local subtensor run, weights read back from chain, verifiable round files, 83 Python and 14 browser tests |
| Testnet | Pending: subnet creation is scripted and waits for test TAO. No NetUID yet. |
| 19 Jan 2027 | Testnet NetUID; BNB Chain track with longer windows and reviewed labels |
| After | Score API pilot in ZeroBots quests, then outside quest and airdrop teams |

## Rules we keep
No named wallet is ever publicly called a bot. Scores are probabilities with reasons, served to the team that
asked. Real-chain labels come only from what wallets did later, never from guesses about who someone is.

Code: https://github.com/zero-bots/sybil-sieve · Site: https://sieve.zerobots.network
