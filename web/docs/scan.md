# Scan a wallet list
The scanner runs the open miner on your own transaction export, inside your browser. Nothing is uploaded.

[Open the scanner](../scan.html)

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

## Read the result

| Verdict | Meaning at the default 50% |
|---|---|
| Suspect | 50% or more. Look at this wallet and the ones it clumps with |
| Review | 30% to 49% |
| Fine | Below 30% |

The main clue tells you why, for example “Same steps as 13 wallets”. Move the slider to be stricter or looser. The download holds every wallet, its score, and how many others share each clue.

## How far to trust it

On 30,000 real wallets from Hop’s airdrop, the 50% line caught 75 in 100 wallets that Hop removed. It also flagged 20 in 100 that Hop kept. Use the score to decide who to look at first, and give people a way to appeal.

- Wallets are compared only with others in the same file. Ten wallets tell you little.
- Two wallets count as starting together within about 30 seconds.
- The map shows the 500 highest scores. The table and download hold all of them.
- Files up to 40 MB are accepted.
