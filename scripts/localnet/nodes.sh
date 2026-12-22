#!/usr/bin/env bash
# Start a 3-authority subtensor localnet (fast-runtime) without Docker, from a node-subtensor binary.
# Usage: SUBTENSOR_BIN=/path/to/node-subtensor bash scripts/localnet/nodes.sh   (RPC: ws://127.0.0.1:9944)
set -euo pipefail
B=${SUBTENSOR_BIN:?set SUBTENSOR_BIN to a fast-runtime node-subtensor binary}
D=${LOCALNET_DIR:-/tmp/ss-localnet}
rm -rf "$D"; mkdir -p "$D"
"$B" build-spec --disable-default-bootnode --raw --chain local > "$D/local.json" 2>/dev/null
for n in one two three; do "$B" key generate-node-key --chain="$D/local.json" --base-path "$D/$n" 2>/dev/null; done
"$B" key insert --base-path "$D/three" --chain="$D/local.json" --scheme Sr25519 --suri //Three --key-type aura
"$B" key insert --base-path "$D/three" --chain="$D/local.json" --scheme Ed25519 --suri //Three --key-type gran
common=(--chain="$D/local.json" --validator --rpc-cors=all --allow-private-ipv4 --discover-local --unsafe-force-node-key-generation)
trap 'kill 0' EXIT INT TERM
"$B" --base-path "$D/one" --one --port 30334 --rpc-port 9944 "${common[@]}" > "$D/one.log" 2>&1 &
"$B" --base-path "$D/two" --two --port 30335 --rpc-port 9945 "${common[@]}" > "$D/two.log" 2>&1 &
"$B" --base-path "$D/three" --name Three --port 30336 --rpc-port 9946 "${common[@]}" > "$D/three.log" 2>&1 &
echo "localnet starting; logs in $D"; wait
