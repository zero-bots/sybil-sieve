# Results
What we measured, how, and what it doesn’t show. Every number comes from a file in the repository.

## Real wallets

Hop Protocol published both the wallets it removed from its 2022 airdrop as sybils and the wallets that kept their tokens. We ran the open miners on 30,000 of them with nothing tuned, in 60 batches of 500.

| Miner | Mean AUC | Worst batch | Removed wallets flagged | Kept wallets flagged |
|---|---|---|---|---|
{hop_rows}

AUC 0.5 is a coin flip. The last row only counts transactions: farm wallets often do little, which explains part of the signal. Hop’s list is a set of decisions and not proof. [Method and limits](https://github.com/zero-bots/sybil-sieve/blob/main/results/hop/HOP.md)

### At each threshold

A stricter line catches fewer farms and hits fewer real people. The scanner shows this row as you move its slider. This table and the two below use the scanner’s model, which has [the crowd correction](#a-fix-for-busy-chains).

| Suspect from | Removed wallets caught | Kept wallets flagged |
|---|---|---|
{curve_rows}

### Quiet wallets are hit harder

Both tables use the 50% line.

| What the wallet had done | Kept wallets | Kept wallets flagged | Removed wallets caught |
|---|---|---|---|
{group_rows}

A wallet with one or two transactions gives little to go on, and it looks like many others. Check those by hand.

| First transaction | Wallets | AUC | Removed wallets caught | Kept wallets flagged |
|---|---|---|---|---|
{month_rows}

### How sure are these numbers?

Drawing the 60 batches again 5,000 times puts the average AUC between {sure_auc}, and the share of kept wallets flagged between {sure_wrong}, in 95% of the draws.

### Which clue should a better miner add?

Each model below learns from 20 batches and is tested on the next one. Sending money to one shared address helps most. Two separate models for quiet and busy wallets did not help.

| Model | AUC | Gain, 95% interval |
|---|---|---|
{clue_rows}

Hop built its list partly from transfers that connect wallets, so this clue may look better here than it would elsewhere.

### How early does a farm show?

The same miner, given only what had happened by then. Waiting mostly saves honest people.

| Days after the batch began | AUC | Removed wallets caught | Kept wallets flagged |
|---|---|---|---|
{early_rows}

### What the wallets did later

Hop’s list is Hop’s opinion. So we also looked at something nobody chose: what {after_wallets} wallets that kept their airdrop did with the tokens on Ethereum in the 30 days after claiming opened, on 9 June 2022. A wallet counts as gathered when it sent tokens to an address it shares with 2 to 49 other claiming wallets. Our scores come from Arbitrum history that ended ten weeks earlier.

| Score before the airdrop | Wallets | Later gathered in one address |
|---|---|---|
{after_rows}

Wallets we scored 30% or higher were gathered nearly three times as often as the rest. The score ranks them with an AUC of {after_auc} ({after_low} to {after_high}).

> **A weak result, and we show it anyway.** Simply counting how few transactions a wallet made reaches {after_count}. So this supports the score only a little. Sharing an address is also not proof: friends can use one exchange account.

### A second airdrop: LayerZero

Hop could be a lucky case. So we ran the unchanged miners on {l0_wallets} other wallets, a year later, against the first sybil list LayerZero published in May 2024. The wallets not on that list claimed the token on Arbitrum. Each wallet is judged by its Arbitrum transactions of April 2023, more than a year before the list. We fixed this design before we saw a score.

| Model | AUC | 95% interval | Listed wallets flagged | Other wallets flagged |
|---|---|---|---|---|
{l0_rows}

The ranking holds: {l0_auc}, close to Hop. **The cut-off doesn’t.** At 50% the graph miner flags {l0_wrong} of the wallets that weren’t listed. On a busy chain thousands of strangers start in the same half minute, and it reads that as a clue. On a quarter of the batches, leaving out the same-moment clue cut the wrongly flagged wallets from 77% to 28%. The script clue alone stays usable: it catches {l0_script_caught} and wrongly flags {l0_script_wrong}.

### A fix for busy chains

The scanner and the `crowd` miner now ask whether a moment was busier than the minutes around it. A wallet gets the same-moment clue only for neighbours beyond what strangers would give there: the local rate plus two standard deviations.

We picked those two settings on half of the batches from both airdrops. These are the other half, 15,000 wallets each:

| Airdrop | Model | AUC | Listed or removed wallets flagged | Other wallets flagged |
|---|---|---|---|---|
{crowd_rows}

It gives up some catches to stop hitting strangers. On LayerZero three wallets in ten are still wrongly flagged, so the score remains a reason to look closer. On our invented batches, where crowds are rare, the correction makes the miner slightly worse. That is why `graph` is still the default miner, and `crowd` is a choice.

> **What isn’t clean here.** LayerZero’s repository is gone, so we read a public copy of the list. Farmers who were never caught count as honest in this test.

## Are honest groups mistaken for farms?

On invented wallets we know the truth. The graph miner at 50%, over 200 rounds:

| Who | Wallets | Flagged |
|---|---|---|
{fair_rows}

Companies and clubs are where a better miner can win. A longer list also causes mistakes when a few exchanges paid everyone:

| Wallets in the list | Single people flagged | With the exchanges named |
|---|---|---|
{size_rows}

> **An earlier test failed.** On BNB Chain we labelled wallets by whether they later sent funds to a shared collector. The miners did worse than a coin flip, because that label mostly marked exchange withdrawals. [We published it anyway](https://github.com/zero-bots/sybil-sieve/blob/main/results/bnb/BNB.md).

## Local run

Eleven miners, 40 rounds, over signed HTTP. [Replay it in your browser](../verify.html).

| Miner | Mean skill | Final share of pay |
|---|---|---|
{run_rows}

The baseline’s skill is high, and it still earns nothing: the graph miner uses the same clues and uses them better.

## Clone farms

Twelve simulated runs, each with its own secret. “Worst” is the largest gain in any single run.

| Farm | Old: one hotkey | Old: whole farm | Now: one hotkey | Now: whole farm | Worst gain |
|---|---|---|---|---|---|
{farm_rows}

“Leader” copies the best model, “runner-up” the second best, and “specialist” a model that uses only one clue.

## Local chain

On 22 December 2026 the subnet ran on a local Bittensor chain with one validator and three miners. The weights read back from chain storage match what the validator sent. That run used the older payout. [Proof file](https://github.com/zero-bots/sybil-sieve/blob/main/results/localnet_proof.json)

## Testnet

[NetUID 797](../live.html) on Bittensor testnet, 27 December 2026: one validator and three miners, all ours. The main run has {tn_rounds} rounds and {tn_sets} weight updates, and every weight recomputes from the public round files with a difference of 0.

| Miner | Model | Incentive on chain |
|---|---|---|
| 1 | Graph | 1.000 |
| 2 | Baseline | 0.000 |
| 3 | Baseline, same answers as miner 2 | 0.000 |

At 50% the graph miner caught {tn_caught} of farm wallets and wrongly flagged {tn_wrong} of honest ones. Nearly all of those mistakes are companies ({tn_company}) and clubs ({tn_club}). Among people on their own it was {tn_human}.

Two things went wrong. The chain takes one weight update per 100 blocks. Our first run sent a second one too early and stopped after 10 rounds, so the validator now records a refusal and carries on. The main run ended when the computer shut down. [Round files and transaction ids](https://github.com/zero-bots/sybil-sieve/tree/main/results/testnet)

## Run it all again

```bash
python sim/run_local.py --rounds 40     # about 5 minutes
python sim/contribution.py              # clone farms
python sim/agreement.py                 # validator agreement
python sim/report.py                    # charts and summary
python scripts/hop_after.py              # what Hop's wallets did later, 2.6 GB
python scripts/l0_track.py               # LayerZero, about 15 GB
node --test tests/js/parity.test.mjs    # the website gives the same answers as the Python code
```
