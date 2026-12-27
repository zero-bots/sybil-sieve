# How pay works
A miner is paid for how much better the combined answer is with it than without it. Copies add almost nothing, so they earn almost nothing.

{figure:flow}

## The question

Each round the validator builds a batch of about 160 wallets, along with every transaction that touches them. It plants farms and real-looking people, so it knows the answers. Three kinds of wallet are mixed, and miners can’t tell which is which:

| Kind | Share | When it counts |
|---|---|---|
| Planted | 40% | This round |
| Delayed | 40% | Three rounds later, against the answer frozen today |
| Filler | 20% | Never |

Some of the people come in groups that look like a farm. Families share one parent who paid them. Companies pay equal wages in the same minute. Clubs are strangers who follow one public guide, so they take the same steps. A miner that uses a single clue gets these wrong.

## Skill

Skill mixes ranking with honest probabilities. A constant, random or upside-down answer scores zero, or close to it.

```text
ranking      = max(0, 2 × AUC − 1)
calibration  = max(0, 1 − log loss ÷ ln 2)
skill        = 0.6 × ranking + 0.4 × calibration
```

A confident mistake costs much more than a hesitant one, because probabilities are what a customer needs to pick a threshold.

## From skill to pay

Skill alone earns nothing. The validator goes through four steps for every graded batch:

1. **Combine.** A logistic regression merges the miners’ answers. It is fitted on earlier batches and tested on this one, so nobody profits from memorising.
2. **Admit.** Miners are taken in order of their track record. A miner joins only if it improves the combined answer by more than 0.004 on average, over at least six batches, and by four standard errors. New miners enter one per batch, and the ones still waiting then start proving themselves again.
3. **Split.** The combined skill is shared by Shapley value: each miner’s average improvement over every possible joining order.
4. **Calibrate.** A miner whose probabilities need correcting loses part of its share.

```python
def reward(miner, admitted, value):
    # value(S) is the skill of the combined answer of the miners in S
    share = shapley(admitted, value)[miner]
    return share * min(1, skill(miner) / value([miner]))
```

Pay then feeds a moving average for each hotkey (10% new, 90% old). The averages, scaled to add up to one, are the weights the validator sets on chain. The full code is in [`contribution.py`](https://github.com/zero-bots/sybil-sieve/blob/main/thresh/contribution.py).

## Why clones don’t pay

{figure:clones}

A clone is made from its source’s answer. It can add noise, but it can’t add information about the wallets. So the combined answer doesn’t improve, and the clone isn’t admitted.

| One specialist adds | Old payout | Payout now |
|---|---|---|
{clone_rows}

Those are shares of all miner pay, averaged over 12 simulated runs. Across 15 types of clone farm, extra clones raised an operator’s share by at most {gain_mean} on average and {gain_worst} in the worst single run.

## Three locks on the validator

**Locked questions.** Before the first round the validator hashes a secret thousands of times and publishes the last hash. Each round reveals one link, which must hash to the link before it. The seed also mixes in a block hash that didn’t exist when the anchor was published, so the validator can’t pick easy rounds for a friend.

{figure:chain}

**A different deck for every miner.** Each miner receives the same wallets under its own private names and in its own order. An answer pasted from another miner names wallets it was never asked about, and is rejected.

**Open books.** With `--rounds-dir`, every round is published after grading: its seed, its answers and its pay rule. [Replay a run in your browser](../verify.html), or rebuild it with [one command](validating.html#check-a-validator).

> On testnet, NetUID 797, each run commits its own anchor first. The 140-round run did so in block 8,750,005 and asked its first question in block 8,750,008.
