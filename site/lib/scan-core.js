// Reads a transaction export and scores its wallets. Pure functions: no page, no network.
import { predict } from "./model.js";

/** Hex addresses ignore case. Solana, Tron and Bitcoin addresses do not. */
export const norm = (a) => (/^0x/i.test(a) ? a.toLowerCase() : a);

/** Splits CSV or TSV text, honouring quoted fields. */
export function table(text) {
  const head = text.slice(0, text.indexOf("\n") + 1 || undefined), sep = ["\t", ";", ","].reduce((a, b) => (head.split(b).length > head.split(a).length ? b : a));
  const rows = [];
  let row = [], cell = "", quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) { if (c !== '"') cell += c; else if (text[i + 1] === '"') { cell += '"'; i++; } else quoted = false; }
    else if (c === '"' && cell.trim() === "") { cell = ""; quoted = true; }
    else if (c === sep) { row.push(cell.trim()); cell = ""; }
    else if (c === "\n") { row.push(cell.trim()); if (row.some(Boolean)) rows.push(row); row = []; cell = ""; }
    else if (c !== "\r") cell += c;
  }
  row.push(cell.trim()); if (row.some(Boolean)) rows.push(row);
  return rows;
}

const FIELDS = {
  src: /^(from|sender|source|from[_ ]?address|src)$/i, dst: /^(to|recipient|receiver|destination|to[_ ]?address|dst)$/i,
  time: /^(unix ?timestamp|unixtimestamp|timestamp|block[_ ]?timestamp|block[_ ]?time|date ?time ?\(utc\)|datetime|date|time)$/i,
  amount: /^(value|amount|quantity|value[_ ]?in.*|value ?\(.*\)|amount ?\(.*\)|value[_ ]?eth)$/i, out: /^value[_ ]?out.*$/i,
  method: /^(method|method ?id|function|action|method[_ ]?name|input|selector)$/i,
};

export function when(s) {
  if (/^\d+(\.\d+)?$/.test(s)) { const n = Number(s); return n > 1e11 ? n / 1000 : n; }
  const t = Date.parse(/[zZ]$|[+-]\d\d:?\d\d$/.test(s) ? s : `${s.replace(" UTC", "").replace(" ", "T")}Z`);
  return Number.isNaN(t) ? null : t / 1000;
}

export function parse(text) {
  const rows = table(text.replace(/^\uFEFF/, "")), problems = [];
  if (rows.length < 2) return { txs: [], skipped: 0, problems: ["The file has no transactions. It needs a header row and at least one row below it."] };
  const col = {};
  for (const [f, re] of Object.entries(FIELDS)) { const i = rows[0].findIndex((h) => re.test(h)); if (i >= 0) col[f] = i; }
  for (const [f, name] of [["src", "from"], ["dst", "to"], ["time", "timestamp"]]) if (col[f] === undefined) problems.push(`No "${name}" column found. Rename the right column to "${name}" and try again.`);
  if (problems.length) return { txs: [], skipped: 0, problems };
  const num = (r, f) => Number((r[col[f]] ?? "").replace(/,/g, "").replace(/[^\d.eE+-].*$/, "")) || 0;
  const txs = [];
  let skipped = 0;
  for (const r of rows.slice(1)) {
    const src = norm(r[col.src] ?? ""), dst = norm(r[col.dst] ?? ""), time = when(r[col.time] ?? "");
    if (!src || !dst || time === null) { skipped++; continue; }
    const method = (r[col.method] ?? "").toLowerCase();
    const act = method.startsWith("0x") ? method.slice(0, 10) : method;
    txs.push({ time, src, dst, amount: num(r, "amount") || num(r, "out"), method: act, plain: PLAIN.has(act) });
  }
  return { txs, skipped, problems: txs.length ? [] : ["No row could be read. Check that the from, to and timestamp columns are filled in."] };
}

const PLAIN = new Set(["", "0x", "transfer", "native transfer", "transfer*"]);

/**
 * Scores wallets that sent at least one transaction, or the given list. Uses the same mapping as our Hop test:
 * ten seconds count as one slot, and a plain payment is a possible funding step.
 * Payments from addresses in `ignore`, such as an exchange, do not count as a shared payer.
 */
export function scan(txs, list = null, ignore = new Set()) {
  const mapped = txs.filter((t) => !(t.plain && ignore.has(t.src))).map((t) => { const { plain } = t; return { slot: Math.floor(t.time / 10), src: t.src, dst: t.dst, amount: t.amount, program: plain ? "system" : t.dst, action: plain ? "transfer" : t.method }; }).sort((a, b) => a.slot - b.slot);
  // without a list, score the wallets that used some app: pure funders and contracts are not claimants
  const wallets = list ? [...new Set(list.map(norm))] : [...new Set(mapped.filter((t) => t.program !== "system").map((t) => t.src))];
  const seen = new Set(mapped.flatMap((t) => [t.src, t.dst]));
  return [...predict(wallets, mapped, { crowd: true })].map(([wallet, r]) => ({ wallet, known: seen.has(wallet), ...r })).sort((a, b) => b.p - a.p);
}

/** Joins several exports. A transaction that is in more than one file counts once. */
export function join(files) {
  const most = new Map(), all = [];
  for (const txs of files) {
    const here = new Map();
    for (const t of txs) {
      const k = `${t.time}|${t.src}|${t.dst}|${t.amount}|${t.method}`, n = (here.get(k) ?? 0) + 1;
      here.set(k, n);
      if (n > (most.get(k) ?? 0)) { most.set(k, n); all.push(t); }
    }
  }
  return all;
}
