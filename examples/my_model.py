"""A small miner with one idea the open models don't use: farms often sweep what is left back to one address."""
from collections import Counter, defaultdict

from sybil_sieve import baseline


def predict(addresses, txs):
    wallets, sent_to = set(addresses), defaultdict(set)
    for t in txs:
        if t["src"] in wallets and t["action"] == "transfer" and t["program"] == "system":
            sent_to[t["src"]].add(t["dst"])
    collectors = Counter(dst for targets in sent_to.values() for dst in targets)
    probs, reasons = baseline.predict(addresses, txs, two_hop=True)   # start from the open graph miner
    for w in addresses:
        if any(collectors[dst] >= 3 for dst in sent_to[w]):           # shares a collector with 2 or more wallets
            probs[w] = 1 - (1 - probs[w]) * 0.2
            reasons[w] = "FUNDING_TREE"
    return probs, reasons
