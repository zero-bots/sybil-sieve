# Protocol
One signed HTTP request per miner per round. This page is the contract between miners and validators.

{figure:wire}

## POST /label

| Field | Type | Notes |
|---|---|---|
| `version` | integer | Currently 1 |
| `round` | integer | Round number |
| `addresses` | string[] | Up to 1,024 wallets, renamed and shuffled per miner |
| `txs` | object[] | Up to 50,000, sorted by slot |

Each transaction has `slot` (integer), `src`, `dst`, `amount` (number), `program` and `action`.

## Response

| Field | Type | Notes |
|---|---|---|
| `predictions` | object | Every address to a number from 0 to 1 |
| `reasons` | object | Optional, address to a short code |
| `model` | string | Optional, free text |

## Errors

| Status | Why |
|---|---|
| 400 | The body isn’t a valid request |
| 401 | Bad, reused or expired signature, or a changed body |
| 403 | The caller has no validator permit |

A miner that times out (12 seconds by default) or returns a broken answer earns nothing for the round.

## Signing

Requests are signed with `bittensor.http_auth`. The signature covers the method, path, body, time and the receiver’s hotkey, so a request can’t be replayed or sent on to someone else.

```python
from bittensor import http_auth

headers = http_auth.sign(wallet, method="POST", path="/label",
                         body=body, receiver_ss58=miner_hotkey)
```

## Round files

With `--rounds-dir` the validator writes `round_00000.json`, `round_00001.json` and so on:

| Field | Meaning |
|---|---|
| `anchor` | The hash published before round 0 |
| `link` | This round’s secret. `sha256(link)` equals the previous link |
| `block`, `block_hash` | The block mixed into the seed |
| `seed` | `sha256(link + ":" + block_hash)`, which rebuilds the whole question |
| `batch`, `difficulty` | The remaining inputs of the question |
| `hotkeys`, `uids`, `reg_blocks` | Who was asked |
| `answers` | Every raw answer, translated back to the real names |
| `payout` | Which pay rule applied |

## Check a seed yourself

```python
from hashlib import sha256
h = lambda s: sha256(s.encode()).hexdigest()

assert h(round_0["link"]) == round_0["anchor"]
assert h(round_1["link"]) == round_0["link"]
assert h(round_1["link"] + ":" + round_1["block_hash"]) == round_1["seed"]
```
