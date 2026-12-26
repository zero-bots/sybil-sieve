// What a scan means for a referral programme, a vote, a season, a funding round or a token. No page, no network.
import { norm, table } from "./scan-core.js";
import { kind } from "./airdrop.js";

/** Wallets above the line that share a payer or a script become one owner. Everyone else stays their own. */
export function owners(res, cut = 0.5) {
  const up = new Map(), find = (x) => { while (up.has(x) && up.get(x) !== x) x = up.get(x); return x; }, tie = (a, b) => { a = find(a); b = find(b); up.set(a, a); up.set(b, b); if (a !== b) up.set(b, a); };
  for (const r of res) if (r.p >= cut) {
    if (r.siblings) tie(`w${r.wallet}`, `f${r.funder}`);
    if (r.script && r.key) tie(`w${r.wallet}`, `s${r.key}`);
  }
  return new Map(res.map((r) => [r.wallet, r.p >= cut ? find(`w${r.wallet}`) : `w${r.wallet}`]));
}

const HEAD = { wallet: /^(wallet|address|wallet[_ ]?address|user[_ ]?address|voter|donor|holder|referee|invited|account|user)$/i, by: /^(referrer|referred[_ ]?by|inviter|invited[_ ]?by)$/i,
  choice: /^(choice|vote|option|project|candidate|grant)$/i, amount: /^(amount|points|score|balance|weight|votes|quantity|value|volume|xp)$/i };

/** Reads a table with a wallet column and the columns named in `need`. */
export function readUse(text, need) {
  const rows = table(text.replace(/^\uFEFF/, "")), at = {};
  for (const k of ["wallet", ...need]) {
    at[k] = (rows[0] ?? []).findIndex((h) => HEAD[k].test(h));
    if (at[k] < 0) return { rows: [], problem: `No "${{ wallet: "wallet", by: "referrer", choice: "choice", amount: "amount" }[k]}" column found. Rename the right column and add the file again.` };
  }
  const out = [];
  for (const r of rows.slice(1)) {
    const wallet = norm(r[at.wallet] ?? ""), row = { wallet };
    if (kind(wallet) === null) continue;
    if (at.by >= 0) row.by = norm(r[at.by] ?? "");
    if (at.choice >= 0) row.choice = r[at.choice] ?? "";
    if (at.amount >= 0) { row.amount = Number((r[at.amount] ?? "").replace(/[, _]/g, "")); if (!Number.isFinite(row.amount) || row.amount < 0) continue; }
    out.push(row);
  }
  return out.length ? { rows: out, problem: "" } : { rows: [], problem: "No row in this file has a wallet address and a number we can read." };
}

const sum = (a) => a.reduce((x, y) => x + y, 0), put = (m, k, v) => (m.get(k) ?? m.set(k, []).get(k)).push(v);
const own = (o, w) => o.get(w) ?? `w${w}`;

/** Referrers with how many they invited, how many of those are suspect, and how many share the referrer's owner. */
export function referrals(rows, o, bad) {
  const by = new Map();
  rows.filter((r) => r.by).forEach((r) => put(by, r.by, r.wallet));
  return [...by].map(([referrer, all]) => ({ referrer, invited: all.length, suspect: all.filter((w) => bad.has(w)).length, self: all.filter((w) => own(o, w) === own(o, referrer)).length })).sort((a, b) => b.self - a.self || b.suspect - a.suspect || b.invited - a.invited);
}
/** Votes for each choice as counted, and without suspect wallets. */
export function votes(rows, bad) {
  const by = new Map();
  rows.forEach((r) => put(by, r.choice, r));
  return [...by].map(([choice, v]) => ({ choice, before: sum(v.map((r) => r.amount ?? 1)), after: sum(v.filter((r) => !bad.has(r.wallet)).map((r) => r.amount ?? 1)) })).sort((a, b) => b.before - a.before);
}
/** A season's table: old place, new place and points, with suspect wallets taken out. */
export function season(rows, bad) {
  const all = [...rows].sort((a, b) => b.amount - a.amount);
  let place = 0;
  return all.map((r, i) => ({ wallet: r.wallet, points: r.amount, before: i + 1, after: bad.has(r.wallet) ? null : ++place }));
}
/** Quadratic funding: each project's share of the match, per wallet and with one owner's gifts added up first. */
export function funding(rows, o) {
  const by = new Map();
  rows.forEach((r) => put(by, r.choice, r));
  const weight = (v, key) => { const m = new Map(); v.forEach((r) => m.set(key(r), (m.get(key(r)) ?? 0) + r.amount)); return sum([...m.values()].map(Math.sqrt)) ** 2 - sum([...m.values()]); };
  const res = [...by].map(([choice, v]) => ({ choice, before: weight(v, (r) => r.wallet), after: weight(v, (r) => own(o, r.wallet)) })), a = sum(res.map((r) => r.before)), b = sum(res.map((r) => r.after));
  return res.map((r) => ({ choice: r.choice, before: a > 0 ? r.before / a : 0, after: b > 0 ? r.after / b : 0 })).sort((x, y) => y.before - x.before);
}
/** The largest holders when one owner's wallets are added up. `share` is of all balances in the file. */
export function holders(rows, o) {
  const by = new Map(), total = sum(rows.map((r) => r.amount)) || 1;
  rows.forEach((r) => put(by, own(o, r.wallet), r));
  const top = (list) => sum(list.sort((a, b) => b - a).slice(0, 10)) / total;
  return { top10: top(rows.map((r) => r.amount)), top10owners: top([...by.values()].map((v) => sum(v.map((r) => r.amount)))),
    list: [...by.values()].map((v) => ({ wallet: v[0].wallet, wallets: v.length, share: sum(v.map((r) => r.amount)) / total })).sort((a, b) => b.share - a.share) };
}

/** What suspect wallets get under four ways to share the same pool. */
export function rules(txs, res, cut = 0.5) {
  const days = new Map(res.map((r) => [r.wallet, new Set()])), apps = new Map(res.map((r) => [r.wallet, new Set()])), o = owners(res, cut), size = new Map();
  for (const t of txs) if (days.has(t.src)) { days.get(t.src).add(Math.floor(t.time / 86400)); if (!t.plain) apps.get(t.src).add(t.dst); }
  o.forEach((k) => size.set(k, (size.get(k) ?? 0) + 1));
  const ways = { "Same for every wallet": () => 1, "By days active": (w) => days.get(w).size, "By number of apps used": (w) => apps.get(w).size, "One share per likely owner": (w) => 1 / size.get(o.get(w)) };
  return Object.entries(ways).map(([rule, f]) => { const all = sum(res.map((r) => f(r.wallet))); return { rule, farm: all ? sum(res.filter((r) => r.p >= cut).map((r) => f(r.wallet))) / all : 0 }; });
}

/** Money that goes back and forth between two addresses: the smaller direction, twice, as a share of all payments. */
export function loops(txs) {
  const way = new Map();
  txs.forEach((t) => { if (t.amount > 0 && t.src !== t.dst) { const k = `${t.src}|${t.dst}`; way.set(k, (way.get(k) ?? 0) + t.amount); } });
  const total = sum([...way.values()]), pairs = [];
  for (const [k, v] of way) { const [a, b] = k.split("|"), back = way.get(`${b}|${a}`); if (back && a < b) pairs.push({ a, b, amount: 2 * Math.min(v, back) }); }
  return { share: total ? sum(pairs.map((p) => p.amount)) / total : 0, pairs: pairs.sort((x, y) => y.amount - x.amount) };
}
