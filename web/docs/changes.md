# Changes
What changed, and why.

## 27 December 2026, on testnet

- **Thresh runs on Bittensor testnet as NetUID 797.** One validator and three miners, all ours. See [the numbers](results.html#testnet) and the [latest rounds](../live.html).
- **Fixed: a refused weight update stopped the validator.** The chain takes one update per 100 blocks. The validator now records the refusal, carries on, and tries again five rounds later.
- **Fixed: a lost connection stopped the validator.** The public testnet node dropped us once, after 153 rounds of a later run. Miner and validator now wait and connect again, and the seed chain continues where it was.

## 26 December 2026, new name

- **Fixed: strangers on a busy chain looked linked.** The scanner now compares each moment with the minutes around it. On LayerZero wallets kept aside for the test, wrong flags fell from {crowd_before} to {crowd_wrong}. See [the numbers](results.html#a-fix-for-busy-chains).
- **Sybil Sieve is now Thresh.** To thresh is to beat grain loose from its husk, which is what the subnet does with wallet lists. The Python package is now `thresh`, so commands read `python -m thresh.scan`. Every old web address still works.

## 26 December 2026, fourth update

- **Fixed: the invented farms started earlier than people did.** A miner could score well by looking at time alone. The second generator removes that and adds companies and clubs. All simulations were rerun, and the old results are kept.
- **Corrected: what clones earn.** The worst single run now covers every number of clones we tried, so it is higher than the figure we gave before: {gain_worst} points, with {gain_mean} on average.
- **A second real airdrop:** LayerZero. The ranking holds, the 50% cut-off doesn’t.
- **New tools:** HTTP API, assistant server, GitHub Action, Telegram bot, Google Sheets script and a claim contract.
- **Campaign tools:** follow a list over weeks, a desk and claim-page box where only the owner sees a verdict, a check of what wallets did later, and outage messages.
- **For miners:** practice sets with answers, an attacker track prototype, and `--model` to run one file. The validator can raise the difficulty by itself.
- **For everyone:** larger text, five languages for the first page, and a page with the latest rounds.
- **New pages:** [watch the miners](../arena.html) with a reason for every payment, and [check your own wallets](../mine.html).
- **Scanner:** referrals, votes, seasons, quadratic funding, holders, money that goes in circles, a review queue and a public summary page.
- **New tests on Hop’s wallets:** intervals, new clues and early detection. The clone farms now run on every change.

## 26 December 2026, third update

- **Scanner desk:** token split, exceptions, decision log, comparison of two settings, claim lists, replies to appeals, a report without addresses and a Merkle tree.
- **Error rates at every threshold**, measured on Hop’s wallets, and split by wallet activity and by month.
- **Fixed:** the scanner turned Solana, Tron and Bitcoin addresses into lower case, which made them wrong in the download.
- **New:** `python -m thresh.scan`, and meanings that appear when you point at a word.

## 26 December 2026, second update

- **Locked questions.** All round seeds now come from one published hash, mixed with a later block hash.
- **Private names.** Every miner gets the batch under its own wallet names and in its own order.
- **Fixed: clones could enter with the leader.** In the first paid round, several miners could qualify at once, before anyone had been admitted to compare them with. Clones then earned a share that faded over a few rounds. Miners now enter one per batch, and the rest start proving themselves again. All simulations were rerun.
- **New:** validator agreement test, `try_model.py`, a second version of the scoring in JavaScript, the farm game, the scanner and this documentation.

## 26 December 2026

- Pay by contribution replaced pay by rank, because farms of disguised clones gained up to 0.31 of all pay under the old rule.
- First test on real wallets with labels from another team (Hop).

## 22 to 23 December 2026

- Ran on a local Bittensor chain and read the weights back.
- Published round files and the script that rechecks them.
- First real-data test on BNB Chain. It failed, and we published why.

## 15 December 2026

- First commit.
