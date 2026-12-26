# Read the code
Where each part lives, in the order a round uses it. Plain Python, no framework.

## One round, file by file

| Step | File | What it does |
|---|---|---|
| 1 | `sybil_sieve/seeds.py` | Fixes every future question with one public hash |
| 2 | `sybil_sieve/generator.py` | Invents people, honest groups and farms |
| 3 | `sybil_sieve/challenge.py` | Picks the batch, hides which wallets count now, later or never |
| 4 | `sybil_sieve/alias.py` | Renames every wallet, differently for each miner |
| 5 | `sybil_sieve/transport.py` | Sends the signed request and checks the signature |
| 6 | `sybil_sieve/reward.py` | Turns answers into skill and finds copies |
| 7 | `sybil_sieve/contribution.py` | Combines the answers and pays what each one added |
| 8 | `sybil_sieve/validator_core.py` | Holds the state between rounds and gives the weights |

`neurons/validator.py` and `neurons/miner.py` connect these steps to Bittensor. The simulations call the same `ValidatorCore`, so a local result is a result of the real code.

## Run one round by hand

```python
from sybil_sieve import baseline
from sybil_sieve.challenge import build_challenge
from sybil_sieve.validator_core import ValidatorCore

core = ValidatorCore()
for n in range(12):
    question = build_challenge("my secret", n)
    good, _ = baseline.predict(question.addresses, question.txs, two_hop=True)
    plain, _ = baseline.predict(question.addresses, question.txs)
    result = core.step(question, ["good", "plain"], [{"predictions": good}, {"predictions": plain}])

print("skill", result["now"]["skill"].round(3))
print("pay  ", core.weights(["good", "plain"]).round(3))
```

It prints how good each answer was, and what the chain would receive:

```text
{hand}
```

The second miner did better in this last round and still earns nothing. Pay follows what a miner added over many rounds, so one good round doesn’t change it.

## The step that decides pay

Three lines carry the idea. `value` is the skill of the combined answer of a set of miners, fitted on earlier batches and tested on this one. This is a shortened version:

```python
v = value([*paid, i])          # with this miner
gain = v - best                # what it added to the miners already paid
admitted = steady(gain)        # clearly above zero over at least 6 batches
```

Admitted miners then share the total by Shapley value. The full version is [contribution.py](https://github.com/zero-bots/sybil-sieve/blob/main/sybil_sieve/contribution.py), with its reasons written at the top.

## Around the core

| Folder | What is in it |
|---|---|
| `sim/` | Local runs, clone farms, validator agreement, practice sets, the attacker track |
| `scripts/` | Real-wallet checks, replay of published rounds, site build |
| `site/lib/` | The same model and scoring in JavaScript, with no library |
| `tests/` | {tests} Python tests, a check that browser and Python agree, and a contract test in a local EVM |
| `results/` | The numbers behind this site, with the runs we replaced |

## Change something

1. Change the code.
2. Run `python -m pytest -q`. It includes 15 clone farms, and fails when one of them gains 15 points or more.
3. Run `python scripts/build_site.py`. Most numbers on these pages are read from `results/` when the site is built.
