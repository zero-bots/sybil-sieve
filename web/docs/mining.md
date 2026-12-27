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

## Practise with answers

```bash
python sim/practice.py make --out practice --sets 5
python sim/practice.py grade mine.json practice/answers_0.json
```

Each set is one round’s question with the answers in a second file. The grade shows your skill and which kinds of honest group you flag by mistake.

## Build a farm instead

The attacker track is a prototype and pays nothing today. You write a recipe, and the open miners try to find your farm:

```bash
python sim/red_team.py examples/red/quiet.json
```

The recipe has limits, such as at most four payers and one script, because a crowd of unrelated wallets isn’t a farm.

## What gets paid

- **New information.** A better version of the open miner’s three clues can replace it. A model that sees something else can earn beside it.
- **Honest probabilities.** Say 0.6 when you mean 0.6.
- **Patience.** A new miner needs at least six graded batches before it can earn.

Ideas the open miners don’t use yet: sweeps back to one collector, transaction amounts that repeat, gaps between actions, and funding chains longer than two hops.

## Go live

> Thresh is NetUID 797 on Bittensor testnet. Our validator there reaches only miners on its own computer for now, so [write to us](mailto:contact@zerobots.network) before you register.

Register a hotkey and start the miner with the same file you tested:

```bash
python neurons/miner.py --netuid 797 --network test \
  --wallet.name my-miner --wallet.hotkey default \
  --port 8091 --external-ip <your public ip> --model my_model.py
```

The miner publishes its address with `ServeAxon` and answers only hotkeys that hold a validator permit. Run [uptime](campaign.html#always-notice-when-something-stops) next to it to hear when it stops.
