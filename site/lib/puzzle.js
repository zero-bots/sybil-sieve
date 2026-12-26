// Turns a compact challenge from data/*.json back into wallets and transactions, and groups wallets by one clue.
import { predict } from "./model.js";

export function open(p) {
  const wallets = p.names.slice(0, p.wallets);
  const txs = p.txs.map(([slot, src, dst, amount, program, action]) => ({ slot, src: p.names[src], dst: p.names[dst], amount, program: p.words[program], action: p.words[action] }));
  const clues = predict(wallets, txs);
  return wallets.map((w, i) => ({ i, name: w, kind: p.kind[i], bot: p.kind[i] === 2, ...clues.get(w), txs: txs.filter((t) => t.src === w || t.dst === w) }));
}

/** Groups by one clue. Returns arrays of wallets, largest first; groups of one are the loners. */
export function groups(ws, clue) {
  const by = new Map();
  if (clue === "slot") {
    const s = ws.filter((w) => w.firstSlot !== undefined).sort((a, b) => a.firstSlot - b.firstSlot), out = [];
    for (const w of s) { const g = out.at(-1); g && w.firstSlot - g.at(-1).firstSlot <= 3 ? g.push(w) : out.push([w]); }
    return [...out, ...ws.filter((w) => w.firstSlot === undefined).map((w) => [w])].sort((a, b) => b.length - a.length);
  }
  if (clue === "script") { // loose match: at least 60% of the steps in common with the first wallet of the group
    const out = [];
    for (const w of ws) {
      const set = new Set(w.key ? w.key.split("\u0001") : []);
      const g = set.size && out.find((x) => { let both = 0; set.forEach((s) => x.set.has(s) && both++); return both / (set.size + x.set.size - both) >= 0.6; });
      g ? g.ws.push(w) : out.push({ set, ws: [w] });
    }
    return out.map((g) => g.ws).sort((a, b) => b.length - a.length);
  }
  for (const w of ws) { const k = w.funder && !w.funder.startsWith("cex_") ? w.funder : `alone ${w.i}`; (by.get(k) ?? by.set(k, []).get(k)).push(w); }
  return [...by.values()].sort((a, b) => b.length - a.length);
}

/** Places groups as clumps on a w by h field: clumps in rows, loners scattered in the space left over. */
export function place(gs, w, h, gap, rnd, pad = 26) {
  const spots = new Map(), taken = [];
  const free = (x, y, r) => taken.every((t) => Math.hypot(t[0] - x, t[1] - y) > t[2] + r);
  for (const g of gs) {
    const r = g.length > 1 ? gap * 0.62 * Math.sqrt(g.length) + gap * 0.9 : gap * 0.62;
    let x, y, tries = 0;
    do { x = pad + r + rnd() * Math.max(1, w - 2 * (pad + r)); y = pad + r + rnd() * Math.max(1, h - 2 * (pad + r)); } while (!free(x, y, r * (tries > 220 ? 0.6 : 1)) && ++tries < 420);
    taken.push([x, y, r]);
    g.forEach((m, i) => { const [a, b] = pack2(i, gap); spots.set(m.i, [x + a, y + b, g.length > 1 ? x : null, y]); });
  }
  return spots;
}
const pack2 = (i, gap) => { const a = i * 2.39996, r = gap * 0.62 * Math.sqrt(i); return [Math.cos(a) * r, Math.sin(a) * r]; };
