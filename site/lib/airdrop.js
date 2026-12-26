// What an airdrop team needs after scoring: read wallet lists, share the tokens, build the Merkle tree. No page, no network.
import { norm, table } from "./scan-core.js";

const KINDS = [["EVM", /^0x[0-9a-f]{40}$/i], ["Sui, Aptos or Starknet", /^0x[0-9a-f]{41,64}$/i], ["Tron", /^T[1-9A-HJ-NP-Za-km-z]{33}$/], ["Bitcoin", /^(bc1[0-9a-z]{25,60}|[13][1-9A-HJ-NP-Za-km-z]{25,33})$/],
  ["Cosmos", /^(?!bc1)[a-z]{2,20}1[02-9ac-hj-np-z]{38,58}$/], ["Solana", /^[1-9A-HJ-NP-Za-km-z]{43,44}$/]];
export const kind = (a) => KINDS.find(([, re]) => re.test(a))?.[0] ?? null;

/** The address type most wallets have, and how many have another one. */
export function chain(wallets) {
  const n = new Map();
  wallets.forEach((w) => n.set(kind(w), (n.get(kind(w)) ?? 0) + 1));
  const [name, most] = [...n].sort((a, b) => b[1] - a[1])[0] ?? [null, 0];
  return { name, others: wallets.length - most };
}

const NAMED = /^(wallet|address|wallet[_ ]?address|user[_ ]?address|(evm|eth|sol|solana)[_ ]?(wallet|address)|claimer|recipient|account)$/i;
/** Reads a list of wallets out of a form or quest export. It takes the named column, or the one that holds the most addresses. */
export function readList(text) {
  const rows = table(text.replace(/^\uFEFF/, ""));
  if (!rows.length) return [];
  let at = rows[0].findIndex((h) => NAMED.test(h));
  if (at < 0) {
    const hits = rows[0].map((_, i) => rows.reduce((n, r) => n + (kind(r[i] ?? "") !== null), 0));
    at = hits.indexOf(Math.max(...hits));
    if (!hits[at]) return [];
  }
  return rows.map((r) => r[at] ?? "").filter((a) => kind(a) !== null).map(norm);
}

/** Payers that first funded many scored wallets. Varied amounts point to an exchange, equal ones to a farm. */
export function busyPayers(txs, wallets, least = 5) {
  const set = new Set(wallets), first = new Map(), by = new Map();
  for (const t of [...txs].sort((a, b) => a.time - b.time)) if (t.plain && set.has(t.dst) && !first.has(t.dst)) first.set(t.dst, t);
  for (const t of first.values()) (by.get(t.src) ?? by.set(t.src, []).get(t.src)).push(t.amount);
  return [...by].filter(([, a]) => a.length >= least).map(([payer, a]) => ({ payer, wallets: a.length, amounts: new Set(a.map((x) => x.toPrecision(2))).size })).sort((a, b) => b.wallets - a.wallets);
}

/** Splits a pool equally, with reduced shares for some verdicts. `part` is {keep, review, suspect}, each from 0 to 1. */
export function split(pool, count, part) {
  const n = count.keep + count.review + count.suspect, weight = count.keep * part.keep + count.review * part.review + count.suspect * part.suspect;
  const one = (k) => (weight ? (pool * part[k]) / weight : 0);
  return { before: n ? pool / n : 0, farmBefore: n ? (pool * count.suspect) / n : 0, farmAfter: one("suspect") * count.suspect, keep: one("keep"), review: one("review"), suspect: one("suspect") };
}

/** Whole token units for every wallet, rounded down so that the sum never exceeds the pool. */
export function amounts(pool, decimals, rows, part) {
  const [whole, frac = ""] = String(pool).split("."), units = BigInt(whole + frac.slice(0, decimals).padEnd(decimals, "0"));
  const w = rows.map((r) => BigInt(Math.round(part[r.verdict] * 100))), all = w.reduce((a, b) => a + b, 0n);
  return all ? rows.map((r, i) => [r.wallet, (units * w[i]) / all]).filter((x) => x[1] > 0n) : [];
}

/* Keccak-256 on 32-bit halves, as Ethereum uses it */
const RC = [1, 0, 0x8082, 0, 0x808a, 0x80000000, 0x80008000, 0x80000000, 0x808b, 0, 0x80000001, 0, 0x80008081, 0x80000000, 0x8009, 0x80000000, 0x8a, 0, 0x88, 0, 0x80008009, 0, 0x8000000a, 0, 0x8000808b, 0, 0x8b, 0x80000000,
  0x8089, 0x80000000, 0x8003, 0x80000000, 0x8002, 0x80000000, 0x80, 0x80000000, 0x800a, 0, 0x8000000a, 0x80000000, 0x80008081, 0x80000000, 0x8080, 0x80000000, 0x80000001, 0, 0x80008008, 0x80000000];
const ROT = [1, 3, 6, 10, 15, 21, 28, 36, 45, 55, 2, 14, 27, 41, 56, 8, 25, 43, 62, 18, 39, 61, 20, 44], PI = [10, 7, 11, 17, 18, 3, 5, 16, 8, 21, 24, 4, 15, 23, 19, 13, 12, 2, 20, 14, 22, 9, 6, 1];
export function keccak(bytes) {
  const s = new Int32Array(50), rate = 136, buf = new Uint8Array(Math.ceil((bytes.length + 1) / rate) * rate), c = new Int32Array(10);
  buf.set(bytes); buf[bytes.length] ^= 1; buf[buf.length - 1] ^= 0x80;
  const view = new DataView(buf.buffer);
  for (let at = 0; at < buf.length; at += rate) {
    for (let i = 0; i < rate / 4; i++) s[i] ^= view.getInt32(at + i * 4, true);
    for (let r = 0; r < 24; r++) {
      for (let x = 0; x < 10; x++) c[x] = s[x] ^ s[x + 10] ^ s[x + 20] ^ s[x + 30] ^ s[x + 40];
      for (let x = 0; x < 5; x++) {
        const p = ((x + 4) % 5) * 2, n = ((x + 1) % 5) * 2, lo = c[p] ^ ((c[n] << 1) | (c[n + 1] >>> 31)), hi = c[p + 1] ^ ((c[n + 1] << 1) | (c[n] >>> 31));
        for (let y = 0; y < 50; y += 10) { s[x * 2 + y] ^= lo; s[x * 2 + 1 + y] ^= hi; }
      }
      let lo = s[2], hi = s[3];
      for (let i = 0; i < 24; i++) {
        const j = PI[i] * 2, k = ROT[i], a = s[j], b = s[j + 1];
        if (k < 32) { s[j] = (lo << k) | (hi >>> (32 - k)); s[j + 1] = (hi << k) | (lo >>> (32 - k)); }
        else { const m = k - 32; s[j] = m ? (hi << m) | (lo >>> (32 - m)) : hi; s[j + 1] = m ? (lo << m) | (hi >>> (32 - m)) : lo; }
        lo = a; hi = b;
      }
      for (let y = 0; y < 50; y += 10) {
        const t = s.slice(y, y + 10);
        for (let x = 0; x < 10; x++) s[y + x] = t[x] ^ (~t[(x + 2) % 10] & t[(x + 4) % 10]);
      }
      s[0] ^= RC[r * 2]; s[1] ^= RC[r * 2 + 1];
    }
  }
  return new Uint8Array(s.buffer.slice(0, 32));
}
export const hex = (b) => `0x${Array.from(b, (x) => x.toString(16).padStart(2, "0")).join("")}`;
const less = (a, b) => { for (let i = 0; i < 32; i++) if (a[i] !== b[i]) return a[i] < b[i]; return false; };

/** The same tree and file format as OpenZeppelin's StandardMerkleTree with ["address", "uint256"]. `list` holds [address, BigInt]. */
export function merkle(list) {
  const leaves = list.map(([a, n], index) => {
    const b = new Uint8Array(64), v = n.toString(16).padStart(64, "0");
    for (let i = 0; i < 20; i++) b[12 + i] = parseInt(a.slice(2 + i * 2, 4 + i * 2), 16);
    for (let i = 0; i < 32; i++) b[32 + i] = parseInt(v.slice(i * 2, i * 2 + 2), 16);
    return { hash: keccak(keccak(b)), index };
  }).sort((a, b) => (less(a.hash, b.hash) ? -1 : 1));
  const size = leaves.length * 2 - 1, tree = new Array(size), values = new Array(list.length), both = new Uint8Array(64);
  leaves.forEach((l, i) => { tree[size - 1 - i] = l.hash; values[l.index] = { value: [list[l.index][0], list[l.index][1].toString()], treeIndex: size - 1 - i }; });
  for (let i = size - 1 - leaves.length; i >= 0; i--) {
    const [a, b] = less(tree[i * 2 + 1], tree[i * 2 + 2]) ? [tree[i * 2 + 1], tree[i * 2 + 2]] : [tree[i * 2 + 2], tree[i * 2 + 1]];
    both.set(a); both.set(b, 32); tree[i] = keccak(both);
  }
  return { format: "standard-v1", leafEncoding: ["address", "uint256"], tree: tree.map(hex), values };
}
