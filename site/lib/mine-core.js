// What links a person's own wallets to each other. No page, no network.
const SOON = 60, DUST = 0.02;

/** Every pair of wallets with what an outside checker would notice about them. */
export function links(txs, own) {
  const set = new Set(own), first = new Map(), steps = new Map(own.map((w) => [w, new Set()])), begin = new Map(), pairs = [], sent = new Map(own.map((w) => [w, new Set()]));
  for (const t of [...txs].sort((a, b) => a.time - b.time)) {
    if (t.plain && t.amount > 0 && set.has(t.dst) && !first.has(t.dst)) first.set(t.dst, t);
    if (!set.has(t.src)) continue;
    if (t.plain) sent.get(t.src).add(t.dst);
    else { steps.get(t.src).add(`${t.dst} ${t.method}`); if (!begin.has(t.src)) begin.set(t.src, t.time); }
  }
  own.forEach((a, i) => own.slice(i + 1).forEach((b) => {
    const why = [], x = first.get(a), y = first.get(b), s = steps.get(a), u = steps.get(b), both = [...s].filter((k) => u.has(k)).length;
    if (sent.get(a).has(b) || sent.get(b).has(a)) why.push("direct");
    if (x && y && x.src === y.src) why.push(Math.abs(x.amount - y.amount) <= 0.15 * Math.max(x.amount, y.amount) ? "payer" : "payer-only");
    if (both >= 2 && both / (s.size + u.size - both) >= 0.6) why.push("steps");
    if (begin.has(a) && begin.has(b) && Math.abs(begin.get(a) - begin.get(b)) <= SOON) why.push("moment");
    if ([...sent.get(a)].some((d) => !set.has(d) && sent.get(b).has(d))) why.push("exit");
    if (why.length) pairs.push({ a, b, why });
  }));
  return pairs.sort((p, q) => q.why.length - p.why.length);
}

/** Payments far below what the wallet normally gets, from senders it never dealt with. */
export function dust(txs, own) {
  const set = new Set(own), res = [];
  for (const w of own) {
    const got = txs.filter((t) => t.plain && t.dst === w && t.amount > 0 && !set.has(t.src)), known = new Set(txs.filter((t) => t.src === w).map((t) => t.dst)), mid = got.map((t) => t.amount).sort((a, b) => a - b)[got.length >> 1];
    got.filter((t) => t.amount < mid * DUST && !known.has(t.src)).forEach((t) => res.push({ wallet: w, from: t.src, amount: t.amount }));
  }
  return res;
}
