# Deploying Thresh on Bittensor testnet

Tested with **bittensor 11.3.11** on Linux (WSL Ubuntu, Python 3.14). The SDK's Rust
dependencies have no Windows wheels, so use Linux, WSL or macOS.

## 0. Install

```bash
python3 -m venv .venv-wsl && . .venv-wsl/bin/activate
pip install -r requirements.txt
python -m pytest -q            # all tests should pass
```

## 1. Wallets (testnet only, never reuse for mainnet)

```bash
btcli wallet create -w sybil-owner -H default      # owner; its hotkey is also the validator
btcli wallet create -w sybil-miner -H m1
btcli wallet new-hotkey -w sybil-miner -H m2
btcli wallet new-hotkey -w sybil-miner -H m3
```

Keys live in `~/.bittensor/wallets`, outside the repo. `.gitignore` blocks key files anyway.

## 2. Test TAO

The testnet faucet is disabled. Ask for test TAO in the Bittensor Discord, sending
the **owner coldkey ss58** address. Prices measured on 2026-12-15:

```bash
btcli -n test subnets create-cost        # -> 1.0 test TAO
btcli -n test subnets list --json        # burn_tao: 0.0005 on subnets that have run for a while
```

On a brand-new subnet the registration burn starts near 1 test TAO per miner, halves every 72 minutes and rises about 26%
after each registration (seen on NetUID 797, 27 December 2026). Wait about four hours, or fund the miner coldkey for it.

Ask for about **5 test TAO**: 1 to create the subnet, 1 to stake the validator,
burns for 3 miners, and fees. Then send about 0.5 to the miner coldkey:

```bash
btcli -n test -w sybil-owner wallet transfer --dest <sybil-miner coldkey ss58> --amount 0.5
```

## 3. Create, set up and run

```bash
bash scripts/testnet_up.sh create                        # prints the new netuid
NETUID=<n> bash scripts/testnet_up.sh setup              # start subnet, register m1..m3, stake validator
NETUID=<n> EXTERNAL_IP=<public ip> bash scripts/testnet_up.sh run
tail -f logs/validator.log                               # per-round skill per uid; SetWeights every 45 rounds: the chain takes one per 100 blocks
btcli -n test subnets metagraph --netuid <n>             # incentive per miner uid after the next epoch
```

`--commit-seeds` (used by `run`) publishes the anchor of the seed chain on chain before the first round. `--rounds-dir` writes one public file per round.

`--local-endpoints` (used by `run`) makes the validator dial `127.0.0.1:<port>`
when all neurons share one host behind NAT. Remote validators use the published
`ip:port`.

## 4. Evidence for judges

- `logs/testnet_rounds.jsonl`: one line per round with block, uid, skill, reward and latency
- `btcli -n test subnets metagraph --netuid <n>`: miner incentive set by Yuma consensus from our weights
- a taostats testnet link for the netuid
