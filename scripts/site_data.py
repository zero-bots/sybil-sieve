"""Build every data file the website reads. No number is typed by hand: the sources are results/*.json and the
challenge generator itself.

    python scripts/site_data.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sybil_sieve import baseline  # noqa: E402
from sybil_sieve.challenge import build_challenge  # noqa: E402

OUT = ROOT / "site" / "data"
OUT.mkdir(exist_ok=True)
load = lambda *p: json.loads(ROOT.joinpath("results", *p).read_text())


def write(name, obj):
    p = OUT / name
    p.write_text(json.dumps(obj, separators=(",", ":")))
    print(f"{p.relative_to(ROOT)}  {p.stat().st_size:,} bytes")


def puzzle(secret, batch, difficulty):
    """One challenge in a compact form: names are indexes, wallets first, then outside addresses."""
    ch = build_challenge(secret, 0, batch_size=batch, difficulty=difficulty)
    ids, steps = {a: i for i, a in enumerate(ch.addresses)}, {}
    at = lambda table, k: table.setdefault(k, len(table))
    txs = [[t["slot"], at(ids, t["src"]), at(ids, t["dst"]), t["amount"], at(steps, t["program"]), at(steps, t["action"])] for t in ch.txs]
    kind = {"human": 0, "human_group": 1, "company": 1, "club": 1, "sybil": 2}
    p, _ = baseline.predict(ch.addresses, ch.txs, two_hop=True)
    return dict(difficulty=difficulty, wallets=len(ch.addresses), names=list(ids), words=list(steps), txs=txs,
                kind=[kind[k] for k in ch.kind], graph=[p[a] for a in ch.addresses])


run = load("local_run.json")
keep = ("round", "wallets", "bots", "txs", "valid", "skill", "reward", "weights", "copy_groups")
write("rounds.json", dict(miners=run["miners"], payout=run["payout"], anchor=run["anchor"],
                          rounds=[{k: r[k] for k in keep} for r in run["log"]]))
write("book.json", load("local_book.json"))
# The first four seeds of each level, whatever the open miner scores on them.
LEVELS = [("Textbook", 0.05), ("Careful", 0.4), ("Paranoid", 0.8)]
write("game.json", [dict(level=name, **puzzle(f"game-{name}-{i}", 56, d)) for name, d in LEVELS for i in range(4)])
write("field.json", puzzle("field", 160, 0.4))
agree, contribution = load("agreement.json"), load("contribution.json")
write("clones.json", dict(clones=agree["clones"], curve=agree["curve"], runs=len(contribution["secrets"])))
hop = load("hop", "summary.json")
write("hop.json", hop | dict(curve=load("hop", "curve.json")["curve"]))
assert len(run["log"]) == run["rounds"] and all(len(r["weights"]) == len(run["miners"]) for r in run["log"])
