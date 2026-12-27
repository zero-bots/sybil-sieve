<img src="site/assets/mark-512.png" width="96" alt="Thresh logo">

# Thresh

**A Bittensor subnet where miners compete to find bot wallets, and validators grade them against ground truth the miners cannot see.**

Airdrops, quests and launchpads lose their budgets to farms of scripted wallets.
Thresh turns sybil detection into an open competition. Miners return
`P(bot)` plus a reason code for each wallet. Validators score them against planted
farms and against labels that only mature rounds later. Accurate, calibrated
models earn emission. Uninformed answers earn nothing. In our simulation, clones of
a model raise its operator's share by at most 1.4 points on average, and by 13.2 in
the worst single run.

Thresh was called Sybil Sieve until 26 December 2026. The repository address and
the website address still carry the old name.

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

   - The best model (`graph`) earns **0.96** of the weight. The payout goes to miners that add something to the
     combined answer. `slot_only` adds a little and earns 0.04. The baseline uses the graph's signals, only less well.
   - The public baseline, 2 exact clones of it, a noisy copy and 5 other weak or adversarial miners earn **0**.
   - This is close to winner-takes-all, and we say so. Miners with really different signals do share: in simulation
     three specialists earn 0.07 / 0.89 / 0.04 ([CONTRIBUTION.md](results/CONTRIBUTION.md)).
   - Rerun on 26 Dec 2026 on the second farm generator. In the first one, farms started earlier than people did, which gave them
     away. Its results are kept in [first-generator](results/first-generator/SUMMARY.md). Under the earlier rank decay graph earned 0.717; that run is
     kept as [rank decay (old rule)](results/rank-decay-old-rule/SUMMARY.md).
   - **It ranks real wallets too.** On the sybil list Hop published for its airdrop (30,000 Arbitrum wallets, 60
     batches) the shipped graph miner reaches a mean AUC of **0.798**, above 0.5 in 59 of 60 batches, with nothing
     tuned. It also flags 20.3% of the wallets that kept their airdrop, so it can't exclude wallets by itself.
     [results/hop/HOP.md](results/hop/HOP.md). Error rates at every threshold: [CURVE.md](results/hop/CURVE.md). Wallets with only one or two
     transactions are flagged by mistake far more often (44.0% at the 50% line with the model the scanner uses).
   - **First check on real BNB Chain data.** Three windows of real USDT transfers (600 wallets each, public
     RPC reads only), with a label held back until later: did the wallet sweep funds to a shared collector? Our
     heuristics scored **worse than a coin flip** (AUC 0.25-0.46) on all three, so real data is much harder than
     the synthetic farms. Dev analysis: they flag contract batch payouts, while the label mostly marks wallets withdrawn from exchange-like hot wallets ; a blind holdout of 3 later windows confirmed it (heuristics 0.21–0.30, "big-service funder" flag 0.79–0.86, stricter label empty), so this label does not measure farming and the next step is a better ground truth. Only totals are published; no wallet is named. [results/bnb/BNB.md](results/bnb/BNB.md).

2. **Clones gain little.** Miners are paid for what they add to one combined answer, tested on batches it was not
   fitted on. A clone, with or without noise, adds nothing its source did not. Across 15 farm types and 12
   simulated runs each, extra clones raised the operator's share by at most 0.014 on average and 0.132 in the worst single run:

   ![clone farms](results/clone_attack.png)

3. **Better models are separated as farms get harder.** Difficulty adds jitter,
   decoy actions, multi-hop funding and CEX-routed funding:

   ![skill vs difficulty](results/skill_vs_difficulty.png)

4. **Ground truth stays hidden.** Each batch is 40% planted wallets (scored now),
   40% delayed-label wallets (scored 3 rounds later, using answers frozen when
   given) and 20% filler (never scored). All three look identical on the wire.
   Addresses are fresh every round and renamed for each miner. The seeds come from a hash chain whose anchor
   is published first, so the validator can't pick easy rounds ([seeds.py](thresh/seeds.py)).

5. **Score your own list.** `python -m thresh.scan transfers.csv --out scores.csv`, or use the scanner on the website, which also
   splits the tokens, keeps a decision log and builds the claim contract's Merkle tree. Nothing is uploaded.

6. **Read next**: [docs/DESIGN.md](docs/DESIGN.md) (incentive math, a table of 12
   attacks and defences), [docs/PROPOSAL.md](docs/PROPOSAL.md) (problem, users,
   roadmap), [docs/TESTNET.md](docs/TESTNET.md) (deploy steps).

## How it works

```
validator: secret seed + block -> challenge (planted farms | delayed wallets | filler) + evidence pack of txs
        -> signed POST /label to every miner (btauth/1, receiver-bound, replay-protected)
        <- {P(bot), reason code} per wallet
        -> skill = 0.6*(2*AUC-1) + 0.4*(1-LogLoss/ln2); +15% unique-catch bonus
        -> paid by contribution: Shapley share of what each miner adds to the combined answer; EMA per hotkey
        -> every 5 rounds: bt.SetWeights -> Yuma consensus -> emission
```

The generator plants the three footprints real farms leave: funding trees,
identical action scripts and same-slot activity. It also plants **hard
negatives**: families funded by one wallet, companies that pay equal wages in one minute, and
clubs of strangers who follow one guide. Over 200 challenges the graph miner flagged 99.9% of
sybils, 0.4% of single people, 0% of families, 87.9% of companies and 69.1% of clubs. Beating it
means telling those last two apart ([FAIRNESS.md](results/FAIRNESS.md)).

## Repo map

| Path | What |
|---|---|
| `thresh/protocol.py` | request/response schema, trust-boundary validation of miner answers |
| `thresh/transport.py` | aiohttp server/client signed with `bittensor.http_auth` |
| `thresh/generator.py` | synthetic world: humans, human groups, sybil farms with difficulty |
| `thresh/challenge.py` | batch builder (planted/delayed/filler) and the delayed-label book |
| `thresh/reward.py` | AUC, log-loss, skill, unique catches, rank decay, copy detection, EMA |
| `thresh/contribution.py` | payout: combined answer, admission test, Shapley split |
| `thresh/validator_core.py` | chain-agnostic validator loop shared by testnet and local run |
| `thresh/baseline.py`, `strategies.py` | baseline heuristic miner, graph miner, adversaries |
| `neurons/miner.py`, `neurons/validator.py` | testnet neurons (`ServeAxon`, metagraph caller policy, `SetWeights`) |
| `sim/contribution.py` | clone farms under the old and new payout |
| `scripts/hop_track.py` | real-data check on Hop's published sybil list |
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
python sim/contribution.py                # clone farms, about 1 minute
python sim/report.py                      # experiments + charts + results/SUMMARY.md
```

Testnet: see [docs/TESTNET.md](docs/TESTNET.md). Subnet creation cost 1 test TAO
on 2026-12-15.

## Testnet status

Live as **NetUID 797** on Bittensor testnet since 27 December 2026, created in block 8,748,854. One validator and three
miners run on one computer, and all four are ours. The main run has 140 rounds and three weight updates, and
every weight recomputes from the public round files with a difference of 0. The seed anchor was committed in block 8,750,005, before the first
round. The chain now pays miner 1 (`graph`) all miner incentive; miners 2 and 3 give the same answers as each other, add nothing to
miner 1 and get 0. Round files, transaction ids and a metagraph snapshot are in [results/testnet](results/testnet).

## Credits

Built by the ZeroBots developer (zerobots.network, contact@zerobots.network). MIT licensed.
