# Changes
What changed, and why.

## 26 December 2026, third update

- **Scanner desk:** token split, exceptions, decision log, comparison of two settings, claim lists, replies to appeals, a report without addresses and a Merkle tree.
- **Error rates at every threshold**, measured on Hop’s wallets, and split by wallet activity and by month.
- **Fixed:** the scanner turned Solana, Tron and Bitcoin addresses into lower case, which made them wrong in the download.
- **New:** `python -m sybil_sieve.scan`, and meanings that appear when you point at a word.

## 26 December 2026, second update

- **Locked questions.** All round seeds now come from one published hash, mixed with a later block hash.
- **Private names.** Every miner gets the batch under its own wallet names and in its own order.
- **Fixed: clones could enter with the leader.** In the first paid round, several miners could qualify at once, before anyone had been admitted to compare them with. Clones then earned a share that faded over a few rounds. Miners now enter one per batch, and the rest start proving themselves again. All simulations were rerun.
- **New:** validator agreement test, `try_model.py`, a second version of the scoring in JavaScript, the farm game, the scanner and this documentation.

## 26 December 2026

- Pay by contribution replaced pay by rank, because farms of disguised clones gained up to 0.31 of all pay under the old rule.
- First test on real wallets with labels from another team (Hop).

## 22 to 23 December 2026

- Ran on a local Bittensor chain and read the weights back.
- Published round files and the script that rechecks them.
- First real-data test on BNB Chain. It failed, and we published why.

## 15 December 2026

- First commit.
