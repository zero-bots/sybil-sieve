// The moving picture at the top of every docs page. Each scene only says where grain i should be at time t; the engine moves it there.
// Units: x runs from 0 to w, y from 0 to 1 (top to bottom). Coral grains are farm wallets, ink grains are people, white is what a miner adds.
import { calm, clamp, dot, ease, mix, pack, random, stage, CORAL, INK } from "./kit.js";

const WHITE = "#FFFFFF", TAU = Math.PI * 2, clumps = [[0.3, 0.36], [0.55, 0.62], [0.78, 0.3]];
const phase = (t, len) => (t % len) / len;
const hop = (p, a, b) => ease(clamp((p - a) / (b - a)));
let words = null;
function letters(word) {          // spots that spell a word, read from a small hidden canvas
  words ??= new Map(); if (words.has(word)) return words.get(word);
  const c = document.createElement("canvas"), g = c.getContext("2d", { willReadFrequently: true }), out = []; c.width = 150; c.height = 34;
  g.font = '700 30px "Space Grotesk", sans-serif'; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(word, 75, 18);
  const d = g.getImageData(0, 0, 150, 34).data; for (let y = 1; y < 34; y += 3) for (let x = 1; x < 150; x += 3) if (d[(y * 150 + x) * 4 + 3] > 110) out.push([x / 150, y / 34]);
  words.set(word, out); return out;
}

/** name: [grains, (i, t, seed, w) => [x, y, radius, colour, jump]]. jump = true moves the grain at once, for loops that start over. */
const SCENES = {
  index: [150, (i, t, s, w) => {            // people fall through, clumps stay on the sieve
    if (i < 39) { const k = i % 3, [a, b] = pack((i / 3) | 0, 0.052); return [w * [0.26, 0.5, 0.74][k] + a, 0.5 + b + Math.sin(t * 2 + k) * 0.008, 1.15, CORAL]; }
    const p = (s.a + t * (0.09 + s.b * 0.05)) % 1; return [w * (0.12 + 0.76 * s.c), p * 1.1 - 0.05, 0.8, INK, p < 0.03]; }, "sieve"],
  mechanism: [132, (i, t, s, w) => {        // three answers meet; the clone's grains add nothing and drop out
    const lane = i % 3, p = (s.a + t * 0.11) % 1, y0 = [0.24, 0.5, 0.76][lane] + (s.b - 0.5) * 0.07;
    if (lane === 2 && p > 0.46) { const q = (p - 0.46) / 0.54; return [w * mix(0.46, 0.56, q), y0 + q * q * 0.6, 0.9, CORAL]; }
    return [w * mix(0.06, 0.96, p), mix(y0, 0.5 + (s.b - 0.5) * 0.16, hop(p, 0.35, 0.6)), p > 0.6 ? 1.2 : 0.9, lane === 2 ? CORAL : p > 0.6 ? WHITE : INK, p < 0.02]; }],
  mining: [160, (i, t, s, w) => {           // a scan line turns a board of wallets into an answer
    const c = i % 20, r = (i / 20) | 0, farm = (c * 7 + r * 11) % 23 < 5, p = phase(t, 7), x = (c + 0.5) / 20, seen = p * 1.25 > x && p < 0.92;
    return [w * mix(0.06, 0.94, x), 0.14 + r * 0.103, seen ? (farm ? 1.6 : 0.65) : 1, seen && farm ? CORAL : INK]; }],
  protocol: [90, (i, t, s, w) => {          // questions go one way, answers come back
    const back = i % 2, p = (s.a + t * 0.16) % 1, x = back ? 1 - p : p;
    return [w * mix(0.2, 0.8, x), 0.5 + (back ? 1 : -1) * Math.sin(x * Math.PI) * (0.17 + s.b * 0.13), 1, back ? WHITE : INK, p < 0.03]; }, "poles"],
  validating: [144, (i, t, s, w) => {       // eight links, each ring made of grains, lit one after another
    const k = (i / 18) | 0, a = (i % 18) / 18 * TAU + t * 0.4 * (k % 2 ? 1 : -1), lit = phase(t, 6) * 9 > k + 0.6, R = Math.min(0.17, w * 0.062);
    return [w * (0.5 + (k - 3.5) * 0.112) + Math.cos(a) * R, 0.5 + Math.sin(a) * R, lit ? 1.05 : 0.7, lit ? WHITE : INK]; }],
  scan: [150, (i, t, s, w) => {             // a list becomes groups
    const p = phase(t, 8), k = i % 5, k5 = (i / 5) | 0, on = hop(p, 0.18, 0.4) * (1 - hop(p, 0.88, 1)), col = i % 25, row = (i / 25) | 0;
    const lx = 0.08 + 0.84 * (col + 0.5) / 25, ly = 0.2 + row * 0.12; if (k > 2 || k5 > 15) return [w * lx, ly, mix(1, 0.7, on), INK];
    const [a, b] = pack(k5, 0.062); return [mix(w * lx, w * clumps[k][0] + a, on), mix(ly, clumps[k][1] + b, on), mix(1, 1.25, on), on > 0.5 ? CORAL : INK]; }],
  campaign: [170, (i, t, s, w) => {         // days pass, and one night a wave arrives
    const p = phase(t, 9) * 1.15, wave = i < 60, day = wave ? 0.66 : s.a, up = wave ? ((i % 6) - 2.5) * 0.011 : 0, there = hop(p, day, day + 0.06), pile = wave ? 0.86 - ((i / 6) | 0) * 0.07 : 0.86 - s.b * 0.12;
    return [w * (0.07 + 0.86 * day) + up, mix(-0.1, pile, there), 0.95, wave ? CORAL : INK, p < 0.02]; }, "floor"],
  api: [140, (i, t, s, w) => {              // anything goes in, three clean lanes come out
    const p = (s.a + t * 0.12) % 1, lane = i % 7 === 0 ? 0 : i % 5 === 0 ? 1 : 2, y0 = 0.1 + s.b * 0.8;
    const y = p < 0.45 ? mix(y0, 0.5 + (s.b - 0.5) * 0.08, hop(p, 0.05, 0.45)) : mix(0.5, [0.24, 0.5, 0.76][lane], hop(p, 0.52, 0.72));
    return [w * mix(0.04, 0.97, p), y, 1, p < 0.52 ? INK : [CORAL, WHITE, INK][lane], p < 0.02]; }, "gate"],
  results: [100, (i, t, s, w) => {          // of 100 wallets that kept Hop's airdrop, 20 are flagged by mistake
    const p = phase(t, 9), c = i % 20, r = (i / 20) | 0, wrong = r === 2, on = hop(p, 0.2, 0.42) * (1 - hop(p, 0.86, 1)), x = w * (0.1 + 0.8 * (c + 0.5) / 20);
    return [x, mix(0.26 + r * 0.12, wrong ? 0.8 : 0.2 + (r > 2 ? r - 1 : r) * 0.12, on), wrong ? mix(1.2, 1.5, on) : 1.2, wrong && on > 0.4 ? CORAL : INK]; }],
  limits: [140, (i, t, s, w) => {           // a patient farm looks like everybody else, until you know
    const farm = i < 34, show = farm && phase(t + s.a * 1.2, 6) > 0.7;
    return [w * (0.06 + 0.88 * s.b) + Math.sin(t * 0.5 + s.a * 9) * 0.02, 0.1 + 0.8 * s.c + Math.cos(t * 0.4 + s.b * 9) * 0.02, show ? 1.4 : 1, show ? CORAL : INK]; }],
  market: [150, (i, t, s, w) => {           // one pot of tokens, split before and after a filter
    const p = phase(t, 8), go = hop(p, 0.08 + s.a * 0.3, 0.3 + s.a * 0.3) * (1 - hop(p, 0.9, 1)), farm = i % 3 === 0 && p > 0.1, back = farm ? hop(p, 0.68, 0.8) * (1 - hop(p, 0.9, 1)) : 0;
    const [a, b] = pack(i, 0.034), n = farm && !back ? (i / 3) | 0 : i, [c, d] = pack(n * (farm ? 1 : 0.7), 0.046), to = farm ? mix(0.8, 0.5, back) : 0.5;
    return [mix(w * 0.18 + a, w * to + c, go), 0.5 + mix(b, d, go), 0.95, farm && go > 0.5 && back < 0.5 ? CORAL : go > 0.5 ? WHITE : INK]; }],
  glossary: [230, (i, t, s, w) => {         // the words themselves
    const W = ["hotkey", "seed", "clone", "weight"], spots = letters(W[((t / 3.4) | 0) % W.length]), [x, y] = spots[i % spots.length], k = Math.min(w * 0.94, 3.6);
    return [w / 2 + (x - 0.5) * k, 0.5 + (y - 0.5) * k * 34 / 150, i >= spots.length ? 0 : 0.8, INK]; }],
  code: [128, (i, t, s, w) => {             // eight files, one after another, hand the batch on
    const k = i % 8, row = (i / 8) | 0, p = phase(t, 6.4) * 8, on = clamp(1 - Math.abs(p - k - 0.5) * 1.4), len = 5 + ((k * 5) % 9);
    return [w * (0.1 + 0.8 * (k + 0.5) / 8) + (row % 2 - 0.5) * 0.06, 0.14 + ((row / 2) | 0) * 0.1 - on * 0.05, row < len + 2 ? 0.9 + on * 0.5 : 0, on > 0.35 ? WHITE : INK]; }],
  changes: [170, (i, t, s, w) => {          // every version adds a ring
    const n = ease(clamp(phase(t, 10) * 1.25)) * 175, [a, b] = pack(i, 0.052), turn = t * 0.12, k = Math.min(1.9, w * 0.75);
    return [w / 2 + (a * Math.cos(turn) - b * Math.sin(turn)) * k, 0.5 + (a * Math.sin(turn) + b * Math.cos(turn)) * 1.0, i < n ? 1 : 0, i > n - 26 ? WHITE : INK]; }],
};

function furniture(ctx, kind, w, h) {
  ctx.strokeStyle = INK; ctx.fillStyle = INK; ctx.lineWidth = Math.max(3, h / 80); ctx.lineCap = "round";
  if (kind === "sieve") { ctx.beginPath(); for (let x = w * 0.09; x <= w * 0.91; x += h * 0.055) { ctx.moveTo(x, h * 0.665); ctx.lineTo(x + h * 0.02, h * 0.665); } ctx.stroke(); }
  if (kind === "floor") { ctx.beginPath(); ctx.moveTo(w * 0.05, h * 0.91); ctx.lineTo(w * 0.95, h * 0.91); ctx.stroke(); }
  if (kind === "gate") { const x = w * 0.45; ctx.beginPath(); ctx.moveTo(x, h * 0.08); ctx.lineTo(x, h * 0.42); ctx.moveTo(x, h * 0.58); ctx.lineTo(x, h * 0.92); ctx.stroke(); }
  if (kind === "poles") for (const x of [0.16, 0.84]) { ctx.beginPath(); ctx.arc(w * x, h / 2, Math.min(h * 0.17, w * 0.09), 0, 7); x < 0.5 ? ctx.fill() : ctx.stroke(); }
}

export function scene(canvas, name) {
  const [n, where, kind] = SCENES[name] ?? SCENES.index, rnd = random(name.length * 97 + 5);
  const g = Array.from({ length: n }, () => ({ a: rnd(), b: rnd(), c: rnd(), x: null, y: 0, r: 0 })), mouse = { x: -9, y: -9 };
  canvas.addEventListener("pointermove", (e) => { mouse.x = e.offsetX; mouse.y = e.offsetY; }); canvas.addEventListener("pointerleave", () => { mouse.x = -9; mouse.y = -9; });
  return stage(canvas, (ctx, w, h, dt, time) => {
    const t = calm ? 3.6 : time + 1.4, k = calm ? 1 : 1 - Math.exp(-dt * 9), size = clamp(h * 0.0205, 4.5, 9) * (n > 200 ? 0.8 : 1);
    if (kind) furniture(ctx, kind, w, h);
    g.forEach((s, i) => {
      let [x, y, r, color, jump] = where(i, t, s, w / h); x *= h; y *= h;
      const dx = x - mouse.x, dy = y - mouse.y, d = Math.hypot(dx, dy) || 1, push = Math.max(0, 70 - d); x += dx / d * push; y += dy / d * push;
      if (s.x === null || jump) { s.x = x; s.y = y; s.r = r; } else { s.x = mix(s.x, x, k); s.y = mix(s.y, y, k); s.r = mix(s.r, r, k); }
      if (s.r > 0.05) dot(ctx, s.x, s.y, s.r * size, color);
    });
  });
}

/** The chute beside "On this page": every section is a sieve, and the grains rest on the one you are reading. */
export function chute(canvas, spots) {
  const rnd = random(4), g = Array.from({ length: 16 }, (_, i) => ({ i, x: rnd(), y: 0, v: 0, wait: i * 0.035 })); let at = 0, since = 0;
  const view = stage(canvas, (ctx, w, h, dt) => {
    const ys = spots(), W = w - 8; since += dt;
    ctx.lineWidth = 3; ctx.lineCap = "round";
    ys.forEach((y, k) => { ctx.strokeStyle = k <= at ? INK : "#0B0D1033"; ctx.setLineDash(k < at ? [2, 7] : []); ctx.beginPath(); ctx.moveTo(4, y); ctx.lineTo(4 + W, y); ctx.stroke(); }); ctx.setLineDash([]);
    for (const b of g) {
      const row = (b.i / 5) | 0, floor = (ys[at] ?? 0) - 6 - row * 7.4, x = 8 + ((b.i % 5) + (row % 2 ? 0.5 : 0)) * (W - 10) / 4.6;
      if (calm) b.y = floor; else if (since > b.wait) { if (b.y < floor) { b.v += 1500 * dt; b.y = Math.min(floor, b.y + b.v * dt); if (b.y === floor) b.v = 0; } else { b.v = 0; b.y = mix(b.y, floor, 1 - Math.exp(-dt * 10)); } }
      dot(ctx, x, b.y, 3.6, b.i % 5 === 2 && row < 2 ? CORAL : INK);
    }
  });
  return (k) => { if (k !== at) { at = k; since = 0; view.redraw(); } };
}
