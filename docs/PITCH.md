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
- **Score:** 60% ranking quality (AUC) + 40% calibration (log loss), a bonus for catching bots few others catch,
  rank decay, and an EMA per hotkey. Near-identical answers form a copy group that is paid once, to its member with
  the best own history, so cloning one good model does not multiply reward.

## Evidence (all from the repo's own output)
- 40-round local run, 11 miners: the graph miner ends with weight 0.7174. The baseline and its two exact copies
  share 0.2331 (0.0777 each). Seven bad or adversarial miners together get 0.0495. The copy group was detected in
  40/40 rounds. (`results/SUMMARY.md`)
- On a hard challenge (difficulty 1.0) the graph miner keeps skill 0.902 while the baseline drops to 0.623, so
  better models earn more as farms get harder.
- Real subtensor localnet: weights set by the validator were read back from chain storage and matched within u16
  rounding; every round file replays to the same weights. (`results/localnet_proof.json`, `scripts/verify_rounds.py`)
- Honest limit: clones that add noise above 0.1 escape copy detection and a 3-clone farm then earns 1.79× a solo
  miner, not 3×. Closing this is on the roadmap.
- First real-data check (BNB Chain USDT, public RPC): our simple "swept to a shared collector within an hour"
  label turned out not to measure farming. In a blind holdout the heuristics scored AUC 0.21–0.30 against it,
  while a "funded by a big exchange-like account" flag alone scored 0.79–0.86. We published that instead of
  flipping the score. Better real labels are the next step. (`results/bnb/BNB.md`)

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
| Now | Working prototype: local subtensor run, weights read back from chain, verifiable round files, 26 tests |
| Testnet | Pending: subnet creation is scripted and waits for test TAO. No NetUID yet. |
| 19 Jan 2027 | Testnet NetUID; BNB Chain track with longer windows and reviewed labels |
| After | Score API pilot in ZeroBots quests, then outside quest and airdrop teams |

## Rules we keep
No named wallet is ever publicly called a bot. Scores are probabilities with reasons, served to the team that
asked. Real-chain labels come only from what wallets did later, never from guesses about who someone is.

Code: https://github.com/zero-bots/sybil-sieve · Site: https://sieve.zerobots.network
