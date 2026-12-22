"""Copy the 40-round local run into a small file the site's round explorer reads (site/data/rounds.json).
No numbers are typed by hand: everything comes from results/local_run.json."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
d = json.loads((ROOT / "results" / "local_run.json").read_text())
keep = ("round", "wallets", "bots", "txs", "valid", "skill", "reward", "weights", "copy_groups")
out = dict(miners=d["miners"], honest=d["honest"], payout=d.get("payout", "even"), code_commit=d.get("code_commit"),
           rounds=[{k: r[k] for k in keep} for r in d["log"]])
p = ROOT / "site" / "data" / "rounds.json"
p.parent.mkdir(exist_ok=True)
p.write_text(json.dumps(out, separators=(",", ":")))
assert len(out["rounds"]) == d["rounds"] and all(len(r["weights"]) == len(out["miners"]) for r in out["rounds"])
print(p, p.stat().st_size, "bytes")
