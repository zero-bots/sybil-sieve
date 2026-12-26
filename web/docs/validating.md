# Run a validator
A validator builds the questions, grades the answers, publishes each round and sets weights.

## Start it

> There is no public NetUID yet. These commands were run on a local chain, except `--commit-seeds`, which is new and hasn’t been tried on a live chain.

```bash
python neurons/validator.py --netuid <N> --network test \
  --wallet.name my-validator --wallet.hotkey default \
  --rounds-dir rounds --log-json rounds.jsonl --commit-seeds
```

| Option | What it does |
|---|---|
| `--batch 160` | Wallets in each round |
| `--difficulty 0.4` | How careful the planted farms are, from 0 to 1 |
| `--rounds-dir` | Publishes one file per round so others can check you |
| `--commit-seeds` | Puts the seed anchor on chain before the first round |
| `--dry-run` | Plans the weight update without sending it |

To see a subnet on your own machine, follow [LOCALNET.md](https://github.com/zero-bots/sybil-sieve/blob/main/docs/LOCALNET.md).

## Check a validator

You need its round files and its log, and no access to the chain or its secrets.

```bash
git clone https://github.com/zero-bots/sybil-sieve && cd sybil-sieve
pip install -r requirements.txt
python scripts/verify_rounds.py --rounds results/localnet/rounds --log results/localnet/rounds.jsonl
```

```text
{verify}
```

The script rebuilds every question from its seed, grades the answers from an empty state and compares each published weight. Files made after 26 December 2026 also carry a seed chain, which it checks link by link.

## Do validators agree?

Every validator asks different questions, but Yuma consensus works best when their weights point the same way. We ran four groups of three simulated validators, each with its own secret, and measured the cosine similarity of their weights. 1 means identical.

| Miners in the subnet | Round 10 | Round 20 | Round 30 | Round 40 | Lowest pair at 40 |
|---|---|---|---|---|---|
{agreement_rows}

Validators start apart, because each asks its own questions, and then move together. The last column is the pair that agreed least.


## Harder questions over time

Start the validator with `--auto-difficulty`. When the best miner averages above 0.93 skill for ten rounds, farms get a little harder. Below 0.75 they get easier. Each round file says how hard it was, so anyone can still rebuild it. We have tested the rule and the round files, and not yet a long live run with it.

## Publish your rounds

```bash
python scripts/live.py --rounds logs/testnet_rounds --log logs/testnet_rounds.jsonl --network test --netuid <N>
```

It rebuilds every round, stops when a published weight doesn’t match, and writes one file for the [latest rounds](../live.html) page: blocks, accuracy, seed anchor and weights.
