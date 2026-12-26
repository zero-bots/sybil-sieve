# API and other tools
Run the open miner from your own code, an AI assistant, a GitHub workflow or the command line. All of it runs on your machine.

## HTTP API

```bash
git clone https://github.com/zero-bots/sybil-sieve && cd sybil-sieve
pip install -r requirements.txt
python -m sybil_sieve.api --port 8090
```

```python
import json, urllib.request

body = {"csv": [open("transfers.csv").read()], "exchanges": ["0xabc"], "threshold": 0.5}
req = urllib.request.Request("http://127.0.0.1:8090/v1/scan", json.dumps(body).encode(),
                             {"Authorization": "Bearer trial"})
print(json.load(urllib.request.urlopen(req))["counts"])
```

| Field | Meaning |
|---|---|
| `csv` | Text of one or more exports. A transaction in two of them counts once |
| `wallets` | Only score these. Leave it out to score every wallet that used an app |
| `exchanges` | Payers that are an exchange or a bridge |
| `threshold` | Suspect from this score. The default is 0.5 |

The answer holds `counts` and one row per wallet with `score`, `verdict` and `clue`.

| Status | Meaning |
|---|---|
| 400 | The body can’t be read. `error` says why |
| 401 | Unknown key |
| 413 | Over 20 MB |
| 429 | More wallets than the key has left today |

**Keys.** Set `SIEVE_KEYS` to `name:key:wallets_per_day`, separated by commas. Without it, the key `trial` may score 100 wallets a day. Counts live in memory and start again at midnight UTC.

**Webhook.** `--webhook https://example.com/hook` sends the totals of every finished scan. It never sends an address.

**Privacy.** Nothing is written to disk and no request is logged. The server listens on your own machine only, so put a TLS proxy in front before you open it to others.

## AI assistants

The MCP server lets an assistant answer “are there farms in this list?” about files on your computer. It has two tools, `scan_wallets` and `explain_wallet`, and makes no network calls. The assistant you connect does see the results.

```json
{"mcpServers": {"sieve": {"command": "python", "args": ["-m", "sybil_sieve.mcp"], "env": {"PYTHONPATH": "/path/to/sybil-sieve"}}}}
```

## GitHub Action

Keep a claim list in a repository and check it on every change:

```yaml
- uses: actions/checkout@v4
- uses: zero-bots/sybil-sieve@main
  with:
    files: exports/transfers.csv
    threshold: "0.7"
    fail-over: "0.3"
```

The run fails when more than 30% of the wallets are suspect. Totals appear in the run summary. Scores go to a CSV in the runner’s temporary folder.

## JavaScript

The scanner’s code has no dependencies and works in a browser or Node:

```js
import { parse, scan } from "./site/lib/scan-core.js";
import fs from "fs";

const { txs } = parse(fs.readFileSync("transfers.csv", "utf8"));
for (const w of scan(txs, null, new Set(["0xabc"]))) console.log(w.wallet, w.p, w.reason);
```

## Telegram bot

For a team’s admins. Send the bot an export in a private chat and it answers with totals and a CSV.

```bash
BOT_TOKEN=... BOT_ADMINS=12345,67890 python integrations/telegram_bot.py
```

Only the listed user ids get an answer, and never in a group. Telegram itself does see the file, so use the [scanner](../scan.html) for a list that must not leave your computer.

## Google Sheets

[google_sheets.gs](https://github.com/zero-bots/sybil-sieve/blob/main/integrations/google_sheets.gs) adds a menu that scores the open sheet through your own copy of the API. It is written against Google’s documentation, and we have not run it inside Google Sheets yet.

## Claim contract

[ReviewedClaim.sol](https://github.com/zero-bots/sybil-sieve/blob/main/contracts/ReviewedClaim.sol) pays the wallets in the Merkle tree that the scanner exports. The tree stays closed for a time you choose, so people can appeal and you can replace it. Once claiming opens, nobody can change it.

> **Not audited and not deployed.** It passes its test in a local EVM and runs on any EVM chain, BNB Chain included. Have it reviewed before it holds real money.
