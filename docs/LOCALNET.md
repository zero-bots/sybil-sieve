# Run Sybil Sieve on a local subtensor chain

This runs a real subtensor chain on one machine (no Docker needed), creates the subnet, registers 1 validator
and 3 miners, runs scoring rounds over signed HTTP, sets weights on chain, then reads them back from chain
storage and recomputes them from the published round files.

Only Substrate dev accounts are used (`//Alice` owns the subnet and validates, `//Bob` owns the miners). Nothing
here touches testnet or mainnet.

## 1. Chain

You need a `node-subtensor` binary built with the `fast-runtime` feature, for example from the opentensor
subtensor localnet image (`target/fast-runtime/release/node-subtensor`).

```bash
SUBTENSOR_BIN=/path/to/node-subtensor bash scripts/localnet/nodes.sh   # 3 authorities, RPC ws://127.0.0.1:9944
```

## 2. Subnet, validator, miners

```bash
.venv-wsl/bin/python scripts/localnet/setup.py          # prints NETUID=<n>
NETUID=<n> bash scripts/localnet/run.sh                  # 3 miners + validator, logs in logs/localnet/
```

`setup.py` turns commit-reveal off: a localnet has no drand beacon to reveal timelocked commits. Testnet
keeps it on.

## 3. Proof

```bash
.venv-wsl/bin/python scripts/localnet/readback.py --netuid <n>     # chain row vs submitted vector -> results/localnet_proof.json
python scripts/verify_rounds.py --rounds logs/localnet/rounds --log logs/localnet/rounds.jsonl
```

`readback.py` reads `SubtensorModule.Weights` for the subnet. It checks that the validator's stored row, once
normalised, equals the last vector the validator logged, within u16 rounding.

`verify_rounds.py` needs no chain and no secrets. It rebuilds each challenge from the revealed seed, replays
scoring from an empty state, and compares every published weight vector.

## Workarounds for an older localnet runtime

The pinned localnet runtime is older than bittensor 11.3.11. Some intents read storage the runtime doesn't
have yet (`CollateralLockShare`, `SubnetEpochConsensus`). So that it still runs:

- `setup.py` sends `burned_register` and `add_stake` as raw calls.
- `neurons/validator.py` falls back to the raw `set_weights` extrinsic when the `SetWeights` intent can't run.
  It sends the same vector, max-upscaled to u16 as the SDK does.
- Miners publish a TEST-NET-3 placeholder IP, because the chain refuses private IPs. The validator dials
  `127.0.0.1` (`--local-endpoints`).

On testnet, the intents are used as they are.
