# Run a campaign
Small tools for the weeks around an airdrop: follow the list, let people answer, check later whether you were right, and notice when something stops.

## No export? Start from a contract

```bash
python scripts/claimants.py 0x<claim contract> --chain base --claim 2024-06-20 --history 2024-06-01 2024-06-07 --out drop
```

It finds every wallet that called the contract on those days and collects their transactions, for Arbitrum and Base. It needs no account and no key, but a day of data can be 2 GB. You can check an airdrop that is already over the same way.

## Before: follow the list

```bash
python -m sybil_sieve.watch campaign.json today.csv --exchange 0xabc...
```

Run it once a day with a fresh export. It says how many wallets are new, how many became suspect, and whether **20 or more new wallets were first paid by the same address**. It ends with code 1 when something needs a look, so a scheduler can mail you.

> `campaign.json` holds your wallet list. Keep it private.

## During: let people answer

The desk shows a verdict only to the person who can sign for the wallet. It never sends the list.

```bash
python -m sybil_sieve.scan transfers.csv --out scores.csv
python -m sybil_sieve.appeals scores.csv --name "Spring airdrop" --origin https://claim.example.org
```

Put a TLS proxy in front of it, copy [widget.js](https://github.com/zero-bots/sybil-sieve/blob/main/site/widget.js) to your site, and add two lines to your claim page:

```html
<script src="widget.js" defer></script>
<wallet-check desk="https://desk.example.org"></wallet-check>
```

[See the box with invented wallets](../claim.html). Answers arrive in `appeals.jsonl`, one line each, with every other wallet the person proved is theirs.

| Call | Who can use it | What it returns |
|---|---|---|
| `GET /v1/message?wallet=` | Anyone | A text to sign, valid for 10 minutes |
| `POST /v1/mine` | The wallet’s owner | Verdict and main clue |
| `POST /v1/appeal` | The wallet’s owner, once | Saves the answer |
| `POST /v1/gate` | Your server, with `SIEVE_GATE_KEY` | Verdict at the moment of a claim or a quest |

Smart-contract wallets sign in another way and don’t work yet. Those people need to write to you.

## After: were you right?

```bash
python -m sybil_sieve.after token_transfers.csv --scores scores.csv --start 2026-03-01 --days 30
```

It compares suspect and other wallets: how many moved the tokens, and how many sent them to an address they share with 2 to 49 others on the list. We ran the same test on Hop’s airdrop: [see what happened](results.html#what-the-wallets-did-later).

## Always: notice when something stops

```bash
python -m sybil_sieve.uptime miner=203.0.113.5:8091 desk=https://desk.example.org/health --webhook https://...
```

You get one message after two missed checks, and one when it is back.
