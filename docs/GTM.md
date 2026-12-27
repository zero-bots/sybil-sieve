# Go-to-market

## Who pays

| Buyer | Pain | What they buy |
|---|---|---|
| Airdrop and points programs | Farms claim a large share of the allocation with scripted wallets | A `P(bot)` and a reason code per wallet before the snapshot |
| Quest platforms | Bots complete quests for rewards | Scores for each wallet at claim time |
| Launchpads and IDO allowlists | One farmer, hundreds of allocations | Allowlist screening |
| DAOs | Vote buying through wallet splitting | Scores at proposal snapshot |
| Other Bittensor subnets | Sybil miners and validators | Scores for their own registrants |

## What they get

- A per-query score API in front of the subnet's validators. Each answer is `P(bot)` plus a reason code (for example
  "shared funder" or "same-block batch"). Teams can then explain an exclusion and handle appeals.
- An open model market. When farm tactics change, miners who adapt earn more, so the scores keep up without one
  vendor's re-training cycle.
- Answers that can be audited: round files let anyone recompute how miners were ranked.

## First users

1. **ZeroBots itself.** ZeroBots runs a human-verification product on BNB Chain, and the developer building this
   subnet runs ZeroBots. Its quest and pass flows are the first place Thresh scores would be used, as a
   second opinion next to its own checks.
2. **BNB Chain projects** running quests and airdrops. They are reached through the ZeroBots channels we
   already have.
3. **Bittensor subnet owners** who want to screen registrations.

## Pricing (planned, not live)

- Per wallet scored, billed in TAO or the subnet's alpha. Revenue buys alpha, linking subnet value to outside demand.
- A free tier for small community airdrops, so the dataset of farm patterns keeps growing.

## Milestones

| When | What |
|---|---|
| Hackathon checkpoint (25 Dec 2026) | Working prototype: local subtensor run with weights read back from chain, verifiable round files |
| Final (19 Jan 2027) | Testnet NetUID (done 27 Dec 2026: 797); BNB Chain data track with longer windows and reviewed label rules (first check done 23 Dec 2026, see results/bnb/BNB.md) |
| After | Score API pilot with ZeroBots quests, then outside quest and airdrop teams |

## Rules we keep

- No named wallet is ever publicly called a bot. Scores are probabilities with reasons, and they are served to the
  team that asked.
- Labels from real chains come only from what wallets did later (for example, funds swept to one collector). They
  never come from guesses about who someone is.
