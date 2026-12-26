#!/usr/bin/env bash
# Bring Sybil Sieve up on Bittensor testnet: 1 owner/validator + 3 miners on one Linux/WSL host.
# Needs ~3 test TAO on the OWNER coldkey (subnet create-cost was 1 test TAO on 2026-12-15) and
# ~0.5 test TAO on the MINER coldkey for burns/fees. Check prices first: btcli -n test subnets create-cost
# Usage:
#   bash scripts/testnet_up.sh create            # step 1: create subnet, prints NETUID
#   NETUID=<n> bash scripts/testnet_up.sh setup  # step 2: activate, register miners, stake validator
#   NETUID=<n> EXTERNAL_IP=<ip> bash scripts/testnet_up.sh run   # step 3: start 3 miners + validator
set -euo pipefail
cd "$(dirname "$0")/.."
OWNER=${OWNER:-sybil-owner}; MINER=${MINER:-sybil-miner}; NET=${NET:-test}
EXTERNAL_IP=${EXTERNAL_IP:-127.0.0.1}
mkdir -p logs

case "${1:-}" in
  create)
    btcli -n "$NET" wallet balance -w "$OWNER"
    btcli -n "$NET" subnets create-cost
    btcli -n "$NET" -w "$OWNER" -H default subnets create
    echo "Now read the new netuid from the output above (or: btcli -n $NET subnets list | grep -i sybil)"
    ;;
  setup)
    : "${NETUID:?set NETUID}"
    btcli -n "$NET" hparams check-start --netuid "$NETUID" || true
    btcli -n "$NET" -w "$OWNER" -H default -y hparams start --netuid "$NETUID" || echo "(start may need the subnet's start delay to pass; re-run setup later)"
    for hk in m1 m2 m3; do
      btcli -n "$NET" -w "$MINER" -H "$hk" -y subnets register --netuid "$NETUID"
    done
    # validator permit needs stake on the owner hotkey in this subnet
    btcli -n "$NET" -w "$OWNER" -H default -y stake add --netuid "$NETUID" --amount "${STAKE:-1}"
    btcli -n "$NET" subnets metagraph --netuid "$NETUID"
    ;;
  run)
    : "${NETUID:?set NETUID}"
    PY=${PY:-.venv-wsl/bin/python}
    i=0
    for pair in "m1 graph" "m2 baseline" "m3 baseline"; do
      set -- $pair
      nohup "$PY" neurons/miner.py --netuid "$NETUID" --network "$NET" --wallet.name "$MINER" --wallet.hotkey "$1" \
        --port $((8091 + i)) --external-ip "$EXTERNAL_IP" --strategy "$2" > "logs/miner_$1.log" 2>&1 &
      i=$((i + 1))
    done
    sleep 20
    nohup "$PY" neurons/validator.py --netuid "$NETUID" --network "$NET" --wallet.name "$OWNER" --wallet.hotkey default \
      --local-endpoints --interval 30 --weights-every 5 --commit-seeds --rounds-dir logs/testnet_rounds --log-json logs/testnet_rounds.jsonl > logs/validator.log 2>&1 &
    echo "running; tail -f logs/validator.log   (stop: pkill -f neurons/)"
    ;;
  *) sed -n 2,9p "$0"; exit 1 ;;
esac
