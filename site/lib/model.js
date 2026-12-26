// The open graph and baseline miners, ported line by line from thresh/baseline.py.
// tests/js/parity.test.mjs checks that both give the same answers.
const near = (a, b) => Math.abs(a - b) <= 0.15 * b;
const count = (sorted, lo, hi) => {
  const at = (x) => { let a = 0, b = sorted.length; while (a < b) { const m = (a + b) >> 1; sorted[m] < x ? a = m + 1 : b = m; } return a; };
  return at(hi + 1) - at(lo);
};

const NEAR = 3, AROUND = 15;
/** Neighbours beyond what this stretch of time would give strangers: the local rate plus two standard deviations. */
const unusual = (slots, s, near) => {
  const first = slots[0], last = slots[slots.length - 1], lo = Math.max(first, s - AROUND), hi = Math.min(last, s + AROUND);
  const chance = (count(slots, lo, hi) - 1) * (Math.min(last, s + NEAR) - Math.max(first, s - NEAR) + 1) / (hi - lo + 1);
  return Math.max(0, near - chance - 2 * Math.sqrt(chance));
};

/** txs must be sorted by slot. Each is {slot, src, dst, amount, program, action}. */
export function features(addresses, txs, twoHop = true, crowd = false) {
  const targets = new Set(addresses), firstIn = new Map(), outs = new Map(addresses.map((w) => [w, []]));
  for (const t of txs) {
    if (t.action === "transfer" && !firstIn.has(t.dst)) firstIn.set(t.dst, t);
    if (targets.has(t.src) && t.program !== "system") outs.get(t.src).push(t);
  }
  const root = (w) => {
    const f = firstIn.get(w)?.src;
    return twoHop && firstIn.has(f) ? firstIn.get(f).src : f;
  };
  const byFunder = new Map(), scripts = new Map(), scriptCount = new Map(), firstAct = new Map();
  for (const w of addresses) {
    if (firstIn.has(w)) (byFunder.get(root(w)) ?? byFunder.set(root(w), []).get(root(w))).push(w);
    const steps = outs.get(w).map((t) => t.program + "\u0000" + t.action), key = steps.join("\u0001");
    scripts.set(w, { key, steps: steps.length, set: new Set(steps) });
    if (steps.length) { scriptCount.set(key, (scriptCount.get(key) ?? 0) + 1); firstAct.set(w, outs.get(w)[0].slot); }
  }
  // wallets with the same set of steps are compared once, so long lists stay fast
  const bySet = new Map();
  for (const [w, s] of scripts) if (s.steps) {
    const k = [...s.set].sort().join("\u0001");
    (bySet.get(k) ?? bySet.set(k, { set: s.set, wallets: [] }).get(k)).wallets.push(w);
  }
  const alike = new Map();
  if (twoHop) {
    const kinds = [...bySet.values()], holders = new Map();
    kinds.forEach((k, i) => k.set.forEach((s) => (holders.get(s) ?? holders.set(s, []).get(s)).push(i)));
    kinds.forEach((k, i) => {
      const shared = new Map();
      k.set.forEach((s) => holders.get(s).forEach((j) => shared.set(j, (shared.get(j) ?? 0) + 1)));
      let n = -1;
      for (const [j, both] of shared) if (both / (k.set.size + kinds[j].set.size - both) >= 0.6) n += kinds[j].wallets.length;
      k.wallets.forEach((w) => alike.set(w, n));
    });
  }
  const slots = [...firstAct.values()].sort((a, b) => a - b), out = new Map();
  for (const w of addresses) {
    const amt = firstIn.get(w)?.amount ?? 0, s = scripts.get(w);
    let siblings = 0;
    if (amt) for (const o of byFunder.get(root(w)) ?? []) if (o !== w && near(firstIn.get(o).amount, amt)) siblings++;
    const same = s.steps ? Math.max(scriptCount.get(s.key) - 1, alike.get(w) ?? 0) : 0;
    const at = firstAct.get(w), beside = at === undefined ? 0 : count(slots, at - NEAR, at + NEAR) - 1;
    out.set(w, { siblings, script: same, slot: crowd && at !== undefined ? unusual(slots, at, beside) : beside, funder: root(w), key: s.key, firstSlot: at, amount: amt });
  }
  return out;
}

export function predict(addresses, txs, { twoHop = true, only = null, crowd = false } = {}) {
  const res = new Map();
  for (const [w, f] of features(addresses, txs, twoHop, crowd)) {
    const parts = { FUNDING_TREE: 1.1 * Math.log1p(f.siblings), SAME_SCRIPT: 1.2 * Math.log1p(f.script), SAME_SLOT: 0.8 * Math.log1p(f.slot) };
    if (only) for (const k in parts) if (k !== only) parts[k] = 0;
    const z = parts.FUNDING_TREE + parts.SAME_SCRIPT + parts.SAME_SLOT - 2.2;
    const top = Object.keys(parts).reduce((a, b) => (parts[b] > parts[a] ? b : a));
    res.set(w, { p: Math.round(1e4 / (1 + Math.exp(-z))) / 1e4, reason: parts[top] > 0.5 ? top : "HUMAN_DIVERSE", ...f });
  }
  return res;
}
