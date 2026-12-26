// The validator's scoring, ported from sybil_sieve/reward.py, contribution.py and validator_core.py,
// so a browser can replay a published run and compare every weight. Checked by tests/js/parity.test.mjs.
const EPS = 0.01, WINDOW = 20, RIDGE = 1, ADMIT = 0.004, ADMIT_T = 4, MIN_BATCHES = 6, HARM = 0.02, MAX_PAID = 8;
const ALPHA = 0.1, UNPROVEN = 0.2, DELAY = 3, PLANTED = 0, DELAYED = 1;
const clip = (x, lo, hi) => Math.min(hi, Math.max(lo, x));
const r9 = (x) => Math.round(x * 1e9) / 1e9;
const mean = (a) => a.reduce((s, x) => s + x, 0) / a.length;
const sd = (a) => { const m = mean(a); return Math.sqrt(a.reduce((s, x) => s + (x - m) ** 2, 0) / (a.length - 1)); };

export function auc(p, y) {
  const order = p.map((_, i) => i).sort((a, b) => p[a] - p[b]);
  let pos = 0, sum = 0;
  for (let i = 0; i < order.length;) {
    let j = i;
    while (j + 1 < order.length && p[order[j + 1]] === p[order[i]]) j++;
    for (let k = i; k <= j; k++) if (y[order[k]] === 1) { pos++; sum += (i + j) / 2 + 1; }
    i = j + 1;
  }
  const neg = p.length - pos;
  return pos && neg ? (sum - pos * (pos + 1) / 2) / (pos * neg) : 0.5;
}

export function skill(p, y) {
  const ll = -mean(p.map((x, i) => { const q = clip(x, EPS, 1 - EPS); return y[i] ? Math.log(q) : Math.log(1 - q); }));
  return 0.6 * Math.max(0, 2 * auc(p, y) - 1) + 0.4 * Math.max(0, 1 - ll / Math.LN2);
}

const logit = (p) => { const q = clip(p, EPS, 1 - EPS); return Math.log(q / (1 - q)); };
const sig = (z) => 1 / (1 + Math.exp(-clip(z, -30, 30)));

function solve(A, b) {
  const n = b.length, M = A.map((r, i) => [...r, b[i]]);
  for (let c = 0; c < n; c++) {
    let p = c;
    for (let r = c + 1; r < n; r++) if (Math.abs(M[r][c]) > Math.abs(M[p][c])) p = r;
    [M[c], M[p]] = [M[p], M[c]];
    for (let r = c + 1; r < n; r++) { const f = M[r][c] / M[c][c]; for (let k = c; k <= n; k++) M[r][k] -= f * M[c][k]; }
  }
  const x = Array(n).fill(0);
  for (let r = n - 1; r >= 0; r--) { let s = M[r][n]; for (let k = r + 1; k < n; k++) s -= M[r][k] * x[k]; x[r] = s / M[r][r]; }
  return x;
}

/** Ridge logistic regression by Newton's method. cols: one array per miner. Intercept last. */
function fit(cols, y) {
  const n = cols.length + 1, at = (k, r) => (k < cols.length ? cols[k][r] : 1), w = Array(n).fill(0);
  const ridge = (k) => (k === n - 1 ? 1e-3 : RIDGE);
  for (let it = 0; it < 25; it++) {
    const H = Array.from({ length: n }, () => Array(n).fill(0)), g = Array(n).fill(0);
    for (let r = 0; r < y.length; r++) {
      let z = 0;
      for (let k = 0; k < n; k++) z += at(k, r) * w[k];
      const q = sig(z), v = q * (1 - q);
      for (let a = 0; a < n; a++) { g[a] += at(a, r) * (y[r] - q); for (let b = 0; b < n; b++) H[a][b] += at(a, r) * at(b, r) * v; }
    }
    for (let k = 0; k < n; k++) { H[k][k] += ridge(k); g[k] -= ridge(k) * w[k]; }
    const step = solve(H, g);
    let big = 0;
    step.forEach((s, k) => { w[k] += s; big = Math.max(big, Math.abs(s)); });
    if (big < 1e-8) break;
  }
  return w;
}

class Contribution {
  batches = []; gain = {}; entered = [];
  admit(hk) {
    const g = this.gain[hk];
    if (g.length < MIN_BATCHES) return false;
    return mean(g) > ADMIT && mean(g) > ADMIT_T * sd(g) / Math.sqrt(g.length);
  }
  score(names, preds, valid, y, sk, priority) {
    const pay = names.map(() => 0);
    if (!y.length) return pay;
    const X = preds.map((p) => p.map(logit)), past = this.batches.flatMap((b) => b.y), bots = past.reduce((a, b) => a + b, 0);
    if (bots > 0 && bots < past.length) {
      const cols = {}, memo = new Map();
      const value = (members) => {
        if (!members.length) return 0;
        const key = members.join();
        if (!memo.has(key)) {
          const w = fit(members.map((k) => cols[k]), past);
          memo.set(key, r9(skill(y.map((_, r) => sig(members.reduce((z, k, a) => z + X[k][r] * w[a], w.at(-1)))), y)));
        }
        return memo.get(key);
      };
      const paid = [];
      let best = 0, newcomer = null;
      const order = names.map((_, i) => i).filter((i) => valid[i]).sort((a, b) => priority[b][0] - priority[a][0] || priority[b][1] - priority[a][1] || a - b);
      for (const i of order) {
        const hk = names[i], col = this.batches.flatMap((b) => b.x[hk] ?? b.y.map(() => 0));
        if (!col.some((x) => x)) continue;
        cols[i] = col;
        const v = value([...paid, i]);
        this.gain[hk] = [...(this.gain[hk] ?? []), r9(v - best)].slice(-WINDOW);
        if (this.admit(hk) && v - best > -HARM && paid.length < MAX_PAID && (this.entered.includes(hk) || newcomer === null)) {
          if (!this.entered.includes(hk)) newcomer = hk;
          paid.push(i); best = v;
        }
      }
      if (newcomer !== null) {
        this.entered.push(newcomer);
        this.gain = Object.fromEntries(Object.entries(this.gain).filter(([hk]) => this.entered.includes(hk)));
      }
      const share = shapley(paid, value).map((x) => Math.max(0, x)), tot = share.reduce((a, b) => a + b, 0);
      const cap = tot > 0 ? Math.min(1, best / tot) : 1;
      paid.forEach((i, a) => { const own = value([i]); pay[i] = r9(share[a] * cap * Math.min(1, own > 0 ? sk[i] / own : 0)); });
    }
    const x = {};
    names.forEach((hk, i) => { if (valid[i]) x[hk] = X[i]; });
    this.batches = [...this.batches, { y, x }].slice(-WINDOW);
    return pay;
  }
}

function shapley(members, value) {
  const n = members.length, comb = (a, b) => { let r = 1; for (let i = 0; i < b; i++) r = r * (a - i) / (i + 1); return r; };
  return members.map((_, a) => {
    let s = 0;
    for (let m = 0; m < 1 << n; m++) {
      if (m >> a & 1) continue;
      const set = members.filter((_, k) => m >> k & 1), more = members.filter((_, k) => (m | 1 << a) >> k & 1);
      s += (value(more) - value(set)) / (n * comb(n - 1, set.length));
    }
    return s;
  });
}

const isCopy = (a, b) => {
  if (mean(a.map((x, i) => Math.abs(x - b[i]))) < 0.02) return true;
  const ma = mean(a), mb = mean(b);
  let ab = 0, aa = 0, bb = 0;
  a.forEach((x, i) => { ab += (x - ma) * (b[i] - mb); aa += (x - ma) ** 2; bb += (b[i] - mb) ** 2; });
  return aa > 1e-18 && bb > 1e-18 && ab / Math.sqrt(aa * bb) > 0.98;
};

/** Replays a published run: {miners, rounds: [{labels, status, answers}]}. Calls back after each round. */
export class Replay {
  constructor(miners) { this.miners = miners; this.scores = miners.map(() => 0); this.history = {}; this.seen = {}; this.pending = []; this.pay = new Contribution(); }
  _apply(r) { this.scores = this.scores.map((s, i) => ALPHA * r[i] + (1 - ALPHA) * s); }
  _score(preds, valid, y) {
    const sk = preds.map((p, i) => (valid[i] && y.length ? skill(p, y) : 0));
    const priority = this.miners.map((m) => [r9((this.history[m] ?? 0) - UNPROVEN / Math.sqrt(Math.max(1, this.seen[m] ?? 0))), 0]);
    return { sk, reward: this.pay.score(this.miners, preds, valid, y, sk, priority) };
  }
  step(round, rd) {
    const valid = rd.answers.map((a) => a !== null), n = rd.labels.length;
    const preds = rd.answers.map((a) => (a ? a.map((x) => x / 1e4) : Array(n).fill(0.5)));
    const pick = (st) => rd.status.flatMap((s, i) => (s === st ? [i] : [])), now = pick(PLANTED), later = pick(DELAYED);
    const cut = (idx) => [preds.map((p) => idx.map((i) => p[i])), valid, idx.map((i) => rd.labels[i])];
    const out = this._score(...cut(now)), copied = new Set();
    preds.forEach((a, i) => preds.forEach((b, j) => { if (i < j && valid[i] && valid[j] && isCopy(a, b)) copied.add(i).add(j); }));
    this.miners.forEach((m, i) => {
      if (!valid[i] || copied.has(i)) return;
      this.seen[m] = (this.seen[m] ?? 0) + 1;
      this.history[m] = m in this.history ? ALPHA * out.sk[i] + (1 - ALPHA) * this.history[m] : out.sk[i];
    });
    this._apply(out.reward);
    this.pending.push([round + DELAY, cut(later)]);
    for (const [, args] of this.pending.filter((p) => p[0] <= round)) this._apply(this._score(...args).reward);
    this.pending = this.pending.filter((p) => p[0] > round);
    const tot = this.scores.reduce((a, b) => a + b, 0);
    return { skill: out.sk, reward: out.reward, weights: this.scores.map((s) => (tot > 0 ? s / tot : 0)) };
  }
}

export async function sha256(text) {
  const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

/** True when every published link hashes to the one before it, back to the anchor. */
export async function checkChain(anchor, links) {
  let prev = anchor;
  for (const link of links) { if (await sha256(link) !== prev) return false; prev = link; }
  return true;
}
