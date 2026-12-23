<img src="site/assets/logo-512.png" width="96" alt="Sybil Sieve logo">

# Sybil Sieve

**A Bittensor subnet where miners compete to find bot wallets, and validators grade them against ground truth the miners cannot see.**

Airdrops, quests and launchpads lose their budgets to farms of scripted wallets.
Sybil Sieve turns sybil detection into an open competition. Miners return
`P(bot)` plus a reason code for each wallet. Validators score them against planted
farms and against labels that only mature rounds later. Accurate, calibrated
models earn emission; uninformed answers and clone farms earn nothing or less
than the leader.

Built on **bittensor 11.3.11**, the current SDK. v11 removed Axon, Dendrite and
Synapse, so the subnet uses its own pydantic protocol with `bittensor.http_auth`
signed requests, and the `ServeAxon` and `SetWeights` intents.

## Judge in 60 seconds

0. **It runs on a real subtensor chain, and anyone can check the weights.** On a local 3-authority
   subtensor, the subnet ran 1 validator and 3 miners for 17 rounds and set weights 5 times. The stored
   weight row read back from chain storage matches what the validator sent
   ([results/localnet_proof.json](results/localnet_proof.json)). The published round files
   ([results/localnet/](results/localnet/)) recompute all 5 weight vectors exactly with
   `python scripts/verify_rounds.py --rounds results/localnet/rounds --log results/localnet/rounds.jsonl`.
   Flipping one miner's answers in one round makes it fail. How to rerun: [docs/LOCALNET.md](docs/LOCALNET.md).
   Scored against each judging criterion: [docs/JUDGING.md](docs/JUDGING.md).

1. **It works end to end.** One validator and 11 miners exchanged real hotkey-signed
   HTTP for 40 rounds through the same `ValidatorCore` the testnet validator runs.
   That was 6,400 wallet labels in total. The weights it produced
   ([results/SUMMARY.md](results/SUMMARY.md)):

   ![final weights](results/final_weights.png)

   - The best honest model (`graph`) earns **0.717** of the weight.
   - The public baseline and 2 exact clones of it were detected as copies in **40/40** rounds. They are paid as one: with equal histories the three tie and split it, 0.078 each, 0.233 together.
   - All 7 adversarial miners together earn **0.0495**: random, constant, all-bot, inverted, slow, noisy and single-signal.
   - Constant, all-bot, inverted and timed-out miners earn exactly **0**.
   - Rerun on 23 Dec 2026 with the shipped copy-group rule. In 4 of 40 rounds the graph model's answers were close
     enough to the baseline group to be grouped with it. The old even split then cut graph's reward to a quarter;
     the new rule pays graph, the only member with its own history (about 0.21 → 0.84 in those 4 rounds). Mostly because of that, graph's weight rose from 0.566 to
     0.717. The old run is kept as [even split (old rule)](results/even-split-old-rule/SUMMARY.md).
   - **First check on real BNB Chain data.** Three windows of real USDT transfers (600 wallets each, public
     RPC reads only), with a label held back until later: did the wallet sweep funds to a shared collector? Our
     heuristics scored **worse than a coin flip** (AUC 0.25-0.46) on all three, so real data is much harder than
     the synthetic farms. Dev analysis: they flag contract batch payouts, while the label mostly marks wallets withdrawn from exchange-like hot wallets ; a blind holdout of 3 later windows confirmed it (heuristics 0.21–0.30, "big-service funder" flag 0.79–0.86, stricter label empty), so this label does not measure farming and the next step is a better ground truth. Only totals are published; no wallet is named. [results/bnb/BNB.md](results/bnb/BNB.md).

2. **The incentive math has a proof, not only a test.** Rewards are rank-decayed
   (`0.5**rank`). Any number of miners that are all worse than the leader can
   never out-earn the leader together. This is property-tested on 200 random
   populations, and the clone-farm experiment shows the same:

   ![clone attack](results/clone_attack.png)

3. **Better models are separated as farms get harder.** Difficulty adds jitter,
   decoy actions, multi-hop funding and CEX-routed funding:

   ![skill vs difficulty](results/skill_vs_difficulty.png)

4. **Ground truth stays hidden.** Each batch is 40% planted wallets (scored now),
   40% delayed-label wallets (scored 3 rounds later, using answers frozen when
   given) and 20% filler (never scored). All three look identical on the wire.
   Addresses are fresh every round, from a validator-private seed.

5. **Read next**: [docs/DESIGN.md](docs/DESIGN.md) (incentive math, a table of 10
   attacks and defences), [docs/PROPOSAL.md](docs/PROPOSAL.md) (problem, users,
   roadmap), [docs/TESTNET.md](docs/TESTNET.md) (deploy steps).

## How it works

```
validator: secret seed + block -> challenge (planted farms | delayed wallets | filler) + evidence pack of txs
        -> signed POST /label to every miner (btauth/1, receiver-bound, replay-protected)
        <- {P(bot), reason code} per wallet
        -> skill = 0.6*(2*AUC-1) + 0.4*(1-LogLoss/ln2); +15% unique-catch bonus
        -> rank decay 0.5**rank; a near-identical copy group is paid once, to its member with the best own history; EMA per hotkey
        -> every 5 rounds: bt.SetWeights -> Yuma consensus -> emission
```

The generator plants the three footprints real farms leave: funding trees,
identical action scripts and same-slot activity. It also plants **hard
negatives**: families funded by one wallet who then act independently. Over 10
challenges the graph miner flagged 99.8% of sybils, 0.4% of humans and 0% of
those human groups (see SUMMARY).

## Repo map

| Path | What |
|---|---|
| `sybil_sieve/protocol.py` | request/response schema, trust-boundary validation of miner answers |
| `sybil_sieve/transport.py` | aiohttp server/client signed with `bittensor.http_auth` |
| `sybil_sieve/generator.py` | synthetic world: humans, human groups, sybil farms with difficulty |
| `sybil_sieve/challenge.py` | batch builder (planted/delayed/filler) and the delayed-label book |
| `sybil_sieve/reward.py` | AUC, log-loss, skill, unique catches, rank decay, copy detection, EMA |
| `sybil_sieve/validator_core.py` | chain-agnostic validator loop shared by testnet and local run |
| `sybil_sieve/baseline.py`, `strategies.py` | baseline heuristic miner, graph miner, adversaries |
| `neurons/miner.py`, `neurons/validator.py` | testnet neurons (`ServeAxon`, metagraph caller policy, `SetWeights`) |
| `sim/run_local.py`, `sim/report.py` | local end-to-end run, experiments, charts, SUMMARY |
| `scripts/testnet_up.sh` | create subnet, register 3 miners, stake, run |
| `tests/` | unit tests for scoring, challenges, protocol and signed transport |

## Run it

Linux, WSL or macOS. bittensor 11's Rust dependencies ship no Windows wheels.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q                       # unit tests
python sim/run_local.py --rounds 40       # real signed HTTP, 11 miners, about 5 minutes
python sim/report.py                      # experiments + charts + results/SUMMARY.md
```

Testnet: see [docs/TESTNET.md](docs/TESTNET.md). Subnet creation cost 1 test TAO
on 2026-12-15.

## Testnet status

Localnet: done (see above). The neurons connect to testnet and read the metagraph. Subnet creation is
scripted, and it is waiting for test TAO: the faucet is disabled and test TAO is
handed out on Discord. The netuid and a metagraph snapshot will be added here
once it is live.

## Credits

Built by the ZeroBots developer (zerobots.network, contact@zerobots.network). MIT licensed.
