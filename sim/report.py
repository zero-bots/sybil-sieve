"""Offline experiments (same scoring code, no network) + charts + results/SUMMARY.md.
Reads results/local_run.json written by sim/run_local.py. Every number in the README
comes from the files this script writes.

    python sim/report.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sybil_sieve import reward  # noqa: E402
from sybil_sieve.challenge import build_challenge  # noqa: E402
from sybil_sieve.strategies import STRATEGIES  # noqa: E402

OUT = ROOT / "results"
BLUE, ORANGE, AQUA, GRAY = "#257de0", "#f47230", "#00b894", "#9c9c9c"
INK, INK2 = "#191919", "#666666"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": "#cccccc", "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.grid": True, "grid.color": "#eeeeee",
                     "figure.dpi": 150})


def vec(strategy, ch):
    p, _ = STRATEGIES[strategy](ch.addresses, ch.txs)
    return np.array([p[a] for a in ch.addresses])


def difficulty_sweep(seeds=8):
    levels = [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]
    res = {s: [] for s in ("graph", "baseline", "slot_only", "random")}
    for d in levels:
        for s in res:
            res[s].append(float(np.mean([reward.skill(vec(s, ch), ch.labels)
                                         for ch in (build_challenge("sweep", k, difficulty=d) for k in range(seeds))])))
    return dict(levels=levels, skill=res)


def clone_attack(rounds=20, sigmas=(0.0, 0.02, 0.05, 0.1, 0.15, 0.2, 0.3), n_clones=3):
    """Population: graph (best honest), baseline (honest original), n_clones noisy copies of baseline.
    Measures the farm's total reward vs what the baseline operator earns alone."""
    rng = np.random.default_rng(7)
    chs = [build_challenge("attack", r) for r in range(rounds)]
    base = {r: (vec("graph", ch), vec("baseline", ch)) for r, ch in enumerate(chs)}
    rows = []
    for sd in sigmas:
        farm, solo, flagged, clone_skill, best = [], [], 0, [], []
        for r, ch in enumerate(chs):
            g, b = base[r]
            clones = [np.clip(b + rng.normal(0, sd, len(b)), 0, 1) if sd else b.copy() for _ in range(n_clones)]
            P = np.vstack([g, b, *clones])
            out = reward.score_batch(P, np.ones(len(P), bool), np.arange(len(b)), ch.labels)
            alone = reward.score_batch(np.vstack([g, b]), np.ones(2, bool), np.arange(len(b)), ch.labels)
            farm.append(out["reward"][1:].sum())
            best.append(out["reward"][0])
            solo.append(alone["reward"][1])
            flagged += any(1 in grp for grp in out["copy_groups"])
            clone_skill.append(out["skill"][2:].mean())
        rows.append(dict(sigma=sd, farm_reward=float(np.mean(farm)), solo_reward=float(np.mean(solo)),
                         ratio=float(np.mean(farm) / np.mean(solo)) if np.mean(solo) else None,
                         flagged_rounds=flagged, rounds=rounds, clone_skill=float(np.mean(clone_skill)),
                         graph_reward=float(np.mean(best))))
    return rows


def per_kind(rounds=10):
    """Mean P(bot) the graph miner assigns per wallet kind (hard negatives = funded human groups)."""
    acc = {}
    for r in range(rounds):
        ch = build_challenge("kinds", r)
        p = vec("graph", ch)
        for k, v in zip(ch.kind, p):
            acc.setdefault(k, []).append(v >= 0.5)
    return {k: dict(flagged_rate=float(np.mean(v)), n=len(v)) for k, v in acc.items()}


def charts(run, sweep, attack):
    names, log = run["miners"], run["log"]
    W = np.array([l["weights"] for l in log])
    honest = set(run["honest"])
    # 1) final weight share
    fw = run["final_weights"]
    order = sorted(names, key=lambda n: fw[n])
    fig, ax = plt.subplots(figsize=(7, 4.2))
    ax.barh(order, [fw[n] for n in order], color=[BLUE if n in honest else GRAY for n in order], height=0.6)
    for i, n in enumerate(order):
        ax.text(fw[n] + 0.005, i, f"{fw[n]:.3f}", va="center", color=INK, fontsize=9)
    ax.set_xlabel("weight the validator sets (share of miner emission)")
    ax.set_title(f"Final weights after {run['rounds']} rounds  (blue = honest models, gray = adversarial)",
                 color=INK, fontsize=9, loc="left")
    ax.grid(axis="y", visible=False)
    fig.tight_layout(); fig.savefig(OUT / "final_weights.png"); plt.close(fig)
    # 2) weights over rounds: graph, baseline clone group, all adversarial
    idx = {n: i for i, n in enumerate(names)}
    series = [("graph miner", W[:, idx["graph"]], BLUE),
              ("baseline + 2 clones (sum)", W[:, [idx["baseline"], idx["copy_1"], idx["copy_2"]]].sum(1), ORANGE),
              ("7 adversarial miners (sum)", W[:, [idx[n] for n in names if n not in honest]].sum(1), GRAY)]
    fig, ax = plt.subplots(figsize=(7, 4))
    for label, y, c in series:
        ax.plot(range(len(y)), y, color=c, lw=2)
        ax.text(len(y) - 0.5, y[-1], " " + label, color=INK, va="center", fontsize=9)
    ax.axvline(3, color="#cccccc", lw=1, ls="--")
    ax.text(3.2, ax.get_ylim()[1] * 0.95, "delayed labels start maturing", color=INK2, fontsize=8)
    ax.set_xlabel("round"); ax.set_ylabel("weight share")
    ax.set_xlim(0, len(y) * 1.45)
    ax.set_title("Who earns emission, round by round (real signed-HTTP run)", color=INK, fontsize=10, loc="left")
    fig.tight_layout(); fig.savefig(OUT / "weights_over_rounds.png"); plt.close(fig)
    # 3) skill vs difficulty
    fig, ax = plt.subplots(figsize=(7, 4))
    for s, c in (("graph", BLUE), ("baseline", ORANGE), ("slot_only", AQUA), ("random", GRAY)):
        y = sweep["skill"][s]
        ax.plot(sweep["levels"], y, color=c, lw=2, marker="o", ms=5)
        ax.text(sweep["levels"][-1] + 0.02, y[-1], " " + s, color=INK, va="center", fontsize=9)
    ax.set_xlim(-0.05, 1.25); ax.set_ylim(-0.05, 1.0)
    ax.set_xlabel("farm difficulty (jitter, decoy actions, multi-hop and CEX-routed funding)")
    ax.set_ylabel("skill (0 = uninformed, 1 = perfect)")
    ax.set_title("Harder farms separate better models from weaker ones", color=INK, fontsize=10, loc="left")
    fig.tight_layout(); fig.savefig(OUT / "skill_vs_difficulty.png"); plt.close(fig)
    # 4) clone attack
    fig, ax = plt.subplots(figsize=(7, 4))
    xs = [r["sigma"] for r in attack]
    for key, label, c in (("graph_reward", "better honest model (graph), alongside the farm", BLUE),
                          ("farm_reward", "farm: baseline + 3 noisy clones (sum)", ORANGE),
                          ("solo_reward", "baseline run once, no farm", GRAY)):
        y = [r[key] for r in attack]
        ax.plot(xs, y, color=c, lw=2, marker="o", ms=5)
        ax.text(xs[-1] + 0.005, y[-1], " " + label, color=INK, va="center", fontsize=8)
    ax.set_xlim(-0.01, xs[-1] * 1.9)
    ax.set_xlabel("noise the attacker adds to each clone (std dev) to dodge copy detection")
    ax.set_ylabel("mean reward per round")
    ax.set_title("Noisy clone farm vs a better model: exact clones split one reward; noisy ones stay below the leader",
                 color=INK, fontsize=9, loc="left")
    fig.tight_layout(); fig.savefig(OUT / "clone_attack.png"); plt.close(fig)


def summary(run, sweep, attack, kinds):
    names, log, fw = run["miners"], run["log"], run["final_weights"]
    S = np.array([l["skill"] for l in log])
    valid = np.array([l["valid"] for l in log])
    honest = set(run["honest"])
    lines = [
        "# Results (generated by sim/report.py from a real run; do not edit by hand)", "",
        f"Local run: {run['rounds']} rounds, {len(names)} miners, {sum(l['wallets'] for l in log)} wallet-labels requested, "
        f"{sum(l['txs'] for l in log)} transactions shipped, wall time {run['seconds']} s.",
        f"Unregistered caller refused by miner: {run['stranger_refused']}.",
        f"Copy-group payout rule: {run.get('payout', 'even')}"
        + (" (the group's reward goes to its member with the best own skill history)" if run.get("payout") == "record"
           else " (the group splits one reward evenly)")
        + f"; validator code at commit {run.get('code_commit', 'unknown')}. "
        "The clone-attack table below scores single rounds with no history, so both rules split the same way there.", "",
        "| miner | honest | mean skill (planted) | answered | final weight |", "|---|---|---|---|---|"]
    for i, n in enumerate(names):
        lines.append(f"| {n} | {'yes' if n in honest else 'no'} | {S[:, i].mean():.3f} | "
                     f"{int(valid[:, i].sum())}/{len(log)} | {fw[n]:.4f} |")
    adv = sum(fw[n] for n in names if n not in honest)
    grp = sum(fw[n] for n in ("baseline", "copy_1", "copy_2"))
    lines += ["", f"Adversarial miners' combined final weight: {adv:.4f}. Graph miner: {fw['graph']:.4f}. "
              f"Baseline + 2 exact clones combined: {grp:.4f}.",
              f"Rounds where the clone group was detected: "
              f"{sum(1 for l in log if any(set(g) >= {'baseline', 'copy_1', 'copy_2'} for g in l['copy_groups']))}/{len(log)}.",
              "", "## Skill vs difficulty (8 challenges per level)", "",
              "| difficulty | " + " | ".join(sweep["skill"]) + " |", "|---" * (len(sweep["skill"]) + 1) + "|"]
    for j, d in enumerate(sweep["levels"]):
        lines.append(f"| {d} | " + " | ".join(f"{sweep['skill'][s][j]:.3f}" for s in sweep["skill"]) + " |")
    lines += ["", "## Clone attack (20 challenges; farm = baseline + 3 noisy clones)", "",
              "| noise sd | clone skill | flagged rounds | farm reward / solo reward | farm reward | graph reward |",
              "|---|---|---|---|---|---|"]
    for r in attack:
        lines.append(f"| {r['sigma']} | {r['clone_skill']:.3f} | {r['flagged_rounds']}/{r['rounds']} | {r['ratio']:.2f} | "
                     f"{r['farm_reward']:.4f} | {r['graph_reward']:.4f} |")
    lines += ["", "## Graph miner: share of wallets flagged as bot, by true kind (10 challenges)", "",
              "| kind | flagged | n |", "|---|---|---|"]
    for k, v in sorted(kinds.items()):
        lines.append(f"| {k} | {v['flagged_rate']:.3f} | {v['n']} |")
    (OUT / "SUMMARY.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    run = json.loads((OUT / "local_run.json").read_text())
    sweep, attack, kinds = difficulty_sweep(), clone_attack(), per_kind()
    (OUT / "experiments.json").write_text(json.dumps(dict(sweep=sweep, attack=attack, kinds=kinds), indent=1))
    charts(run, sweep, attack)
    summary(run, sweep, attack, kinds)
    print((OUT / "SUMMARY.md").read_text())
