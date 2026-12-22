#!/usr/bin/env bash
# Run 3 miners + the validator against a localnet subnet made by setup.py.
# The chain refuses private IPs, so miners publish a TEST-NET-3 placeholder; the validator dials 127.0.0.1 (--local-endpoints).
# Usage: NETUID=<n> bash scripts/localnet/run.sh     (stop: pkill -f "neurons/.*--network ws://127.0.0.1")
set -euo pipefail
cd "$(dirname "$0")/../.."
: "${NETUID:?set NETUID}"
PY=${PY:-.venv-wsl/bin/python}; NET=${NET:-ws://127.0.0.1:9944}; WP=$HOME/.sybil-sieve/localnet-wallets
mkdir -p logs/localnet
i=0
for pair in "m1 graph" "m2 baseline" "m3 baseline"; do
  set -- $pair
  nohup "$PY" neurons/miner.py --netuid "$NETUID" --network "$NET" --wallet.path "$WP" --wallet.name sieve-miner \
    --wallet.hotkey "$1" --port $((8191 + i)) --external-ip 203.0.113.10 --strategy "$2" > "logs/localnet/miner_$1.log" 2>&1 &
  i=$((i + 1))
done
sleep 15
rm -f "$HOME/.sybil-sieve/localnet_validator_state.json"  # fresh state, so the published rounds replay from zero
exec "$PY" neurons/validator.py --netuid "$NETUID" --network "$NET" --wallet.path "$WP" --wallet.name sieve-owner \
  --wallet.hotkey default --local-endpoints --interval 10 --weights-every 3 \
  --state "$HOME/.sybil-sieve/localnet_validator_state.json" --log-json logs/localnet/rounds.jsonl --rounds-dir logs/localnet/rounds
