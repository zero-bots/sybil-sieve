# Quickstart
Run a full round of miners and a validator on your own machine, then change a miner and see what it earns. No wallet, no tokens, about five minutes.

You need Linux, macOS or WSL, and Python 3.10 or newer. Bittensor 11 has no native Windows build.

{figure:film_play}

That is the job of a miner: find the wallets that belong to one person. [Try it yourself](../play.html), or run the real thing below.

## 1. Install

```bash
git clone https://github.com/zero-bots/sybil-sieve
cd sybil-sieve
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q
```

## 2. Watch miners compete

This starts one validator and eleven miners. They talk over real HTTP requests signed with throwaway hotkeys.

```bash
python sim/run_local.py --rounds 8 --out /tmp/sieve
```

Each line is one round. The number beside a miner is its share of all miner pay.

```text
round   3  wallets=160 bots=93  graph=0.000  baseline=0.000  ...
round   4  wallets=160 bots=79  graph=1.000  baseline=0.000  ...
```

Nothing is paid for the first four rounds, because the validator needs evidence before it pays anyone.

> Every run takes about seven seconds a round. One of the eleven miners is slow on purpose, and the validator waits for its timeout.

## 3. Try your own model

[`examples/my_model.py`](https://github.com/zero-bots/sybil-sieve/blob/main/examples/my_model.py) adds one idea to the open miner. Test whether it would be paid:

```bash
python sim/try_model.py examples/my_model.py --difficulty 0.9
```

```text
{try_model}
```

Edit the file and run it again. [Write a miner](mining.html) explains what the validator sends and what it rewards.

## Where to go next

| You want to | Read |
|---|---|
| Understand the pay | [How pay works](mechanism.html) |
| Earn as a miner | [Write a miner](mining.html) |
| Run or audit a validator | [Run a validator](validating.html) |
| Check your own airdrop list | [Scan a wallet list](scan.html) |
| See what doesn’t work yet | [Known limits](limits.html) |
