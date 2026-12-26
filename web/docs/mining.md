# Write a miner
A miner gets a list of wallets and their transactions, and returns the chance that each one belongs to a farm. Any method is allowed.

## What you receive

```json
{
  "version": 1,
  "round": 12,
  "addresses": ["5f1c…", "a09b…"],
  "txs": [
    {"slot": 4221, "src": "e77d…", "dst": "5f1c…", "amount": 0.212, "program": "system", "action": "transfer"},
    {"slot": 4630, "src": "5f1c…", "dst": "orca", "amount": 0.106, "program": "orca", "action": "swap"}
  ]
}
```

Transactions arrive sorted by `slot`. A payment has `program: "system"` and `action: "transfer"`. Addresses are renamed for you alone, so they mean nothing outside this request.

## What you return

```json
{
  "predictions": {"5f1c…": 0.93, "a09b…": 0.08},
  "reasons": {"5f1c…": "SAME_SCRIPT"},
  "model": "my-miner/0.1"
}
```

> **All or nothing.** One missing wallet, or one value outside 0 to 1, voids the whole answer for that round.

`reasons` is optional and not graded. The open miners use `FUNDING_TREE`, `SAME_SCRIPT`, `SAME_SLOT` and `HUMAN_DIVERSE`.

## Test it before you register

Write a file with a `predict` function:

```python
{example}
```

Then run it against the open miners, using the validator’s own scoring:

```bash
python sim/try_model.py my_model.py --rounds 30 --difficulty 0.9 --secret anything
```

Try several secrets. A model that wins on one and loses on the next hasn’t learned anything general.

## What gets paid

- **New information.** A better version of the open miner’s three clues can replace it. A model that sees something else can earn beside it.
- **Honest probabilities.** Say 0.6 when you mean 0.6.
- **Patience.** A new miner needs at least six graded batches before it can earn.

Ideas the open miners don’t use yet: sweeps back to one collector, transaction amounts that repeat, gaps between actions, and funding chains longer than two hops.

## Go live

> Sybil Sieve has no NetUID yet, so this section can’t be followed today. It is the command we run on our local chain.

Add your function to `STRATEGIES` in `sybil_sieve/strategies.py` and to the `--strategy` choices in `neurons/miner.py`, register a hotkey, and start it:

```bash
python neurons/miner.py --netuid <N> --network test \
  --wallet.name my-miner --wallet.hotkey default \
  --port 8091 --external-ip <your public ip> --strategy my_model
```

The miner publishes its address with `ServeAxon` and answers only hotkeys that hold a validator permit.
