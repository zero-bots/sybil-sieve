# Scan a wallet list
The scanner runs the open miner on your own transaction export, inside your browser. Nothing is uploaded.

[Open the scanner](../scan.html)

{figure:film_scan}

## Prepare the file

Use a CSV or TSV with a header row and one transaction per line. Column names are matched loosely:

| Needed | Also accepted |
|---|---|
| `from` | sender, source, from_address |
| `to` | recipient, receiver, destination, to_address |
| `timestamp` | unixtimestamp, block_time, datetime (UTC), date |
| `value` *(optional)* | amount, Value(ETH), Value_IN(ETH) |
| `method` *(optional)* | function, action, methodId, input |

```text
from,to,timestamp,value,method
0xfund…,0xaaa…,2026-03-02 08:00:00,0.05,Transfer
0xaaa…,0xdex…,2026-03-02 08:21:14,0.02,Swap
```

> Include the payments that funded each wallet. Without them the scanner can’t see a shared payer, and that is one of its three clues.

You can add several files at once. A transaction that appears in two exports counts once. A file that only lists wallets, such as a form or quest export, becomes the claim list: only those wallets get scored, and repeats are removed.

## Read the result

| Verdict | Meaning at the default 50% |
|---|---|
| Suspect | 50% or more. Look at this wallet and the ones it clumps with |
| Review | 30% to 49% |
| Fine | Below 30% |

The main clue tells you why, for example “Same steps as 13 wallets”. As you move the slider, two numbers show how often that setting was right and wrong on Hop’s real wallets.

## Decide

- **Share the tokens.** Type the pool and choose what review and suspect wallets get. You see how much would reach suspects with and without the filter.
- **Exchanges and bridges.** Payers that funded five or more wallets are listed. Tick the ones you know are an exchange, and they stop linking people to each other. Many different amounts are typical of an exchange.
- **Never exclude.** Paste team, market maker and partner wallets.
- **Your decision.** Change any wallet by hand. Each change goes into a log with the time, your name, and the verdict before and after.
- **Compare.** Remember one setting, change something, and see how many wallets moved.
- **Write a reply.** For a wallet that was held back, you get a draft answer that names the clue and says what would clear it up.

## See what it changed

Choose what the list was for, and add a second CSV where one is needed.

| Purpose | Second file needs | You get |
|---|---|---|
| Sharing tokens | Nothing | What farms would get under four rules: per wallet, by days active, by apps used, or per likely owner |
| Referrals | wallet, referrer | Who probably invited their own wallets |
| A vote | wallet, choice, and votes if they differ | The result with and without suspects |
| Points season or mint list | wallet, points | Places with and without suspects |
| Quadratic funding | wallet, project, amount | Each project’s share of the match when one owner counts once |
| Token holders | wallet, balance | How much the ten largest likely owners hold |
| Trading | Nothing. Load the transfers of one token | How much money only went back and forth |

Above the map you also see about how many owners are behind the wallets. It merges suspects who share a payer or the same steps, so it is an estimate.

## Take it with you

| Download | What is in it |
|---|---|
| Results | Wallet, score, verdict, who decided, main clue. All wallets or one verdict |
| Decision log | Every change made by hand |
| Report | Totals, settings and error rates, with no address. Save it as a PDF from the print window |
| Review queue | The review wallets, shared out between the reviewers you name |
| Public summary page | A page for your community: totals, reasons and error rates, with no address |
| Share image | One percentage and no address |
| Merkle tree | Address and amount for every paid wallet, in the format of OpenZeppelin’s `StandardMerkleTree`. EVM addresses only |

The page keeps the totals of your last eight scans on your device, never the addresses. “Forget them” removes them.

## From the command line

The same reading and the same model, without a browser:

```bash
python -m sybil_sieve.scan transfers.csv --out scores.csv
python -m sybil_sieve.scan transfers.csv --wallets claimers.txt --exchange 0xabc --threshold 0.7
```

Check that a claim file pays what you expect before you put its root in a contract:

```js
import { StandardMerkleTree } from "@openzeppelin/merkle-tree";
import fs from "fs";

const tree = StandardMerkleTree.load(JSON.parse(fs.readFileSync("wallet-scan-merkle.json")));
console.log(tree.root);
for (const [i, [address, amount]] of tree.entries()) console.log(address, amount, tree.getProof(i));
```

## How far to trust it

On 30,000 real wallets from Hop’s airdrop, the 50% line caught 75 in 100 wallets that Hop removed. It also flagged 20 in 100 that Hop kept. Use the score to decide who to look at first, and give people a way to appeal.

- Wallets are compared only with others in the same file. Ten wallets tell you little.
- Two wallets count as starting together within about 30 seconds.
- The map shows the 500 highest scores. The table and download hold all of them.
- Files up to 40 MB are accepted.
