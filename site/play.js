import { $, $$, calm, clamp, mix, load, stage, dot, ring, random, el, LIME, INK, CORAL, LIGHT, FOG } from "./lib/kit.js";
import { open, groups, place } from "./lib/puzzle.js";

const board = $(".arena canvas"), clock = $(".clock"), info = $(".dossier"), start = $(".start"), done = $(".done"), after = $(".after");
const rounds = await load("game.json").catch(() => null);
if (!rounds) { info.textContent = "The puzzles did not load. Check your connection and reload the page."; throw new Error("no puzzles"); }

let at = 0, ws = [], spots = [], marked = new Set(), clue = "none", state = "ready", left = 60, hover = -1, W = 0, H = 0, clump = [], pulse = 0;
const order = [0, 4, 8, 1, 5, 9, 2, 6, 10, 3, 7, 11];  // textbook, careful, paranoid, and round again
const radius = () => clamp(Math.min(W, H) / 48, 7, 12);
const short = (a) => (a.startsWith("cex_") ? `${a.split("_")[1][0].toUpperCase()}${a.split("_")[1].slice(1)} exchange` : `${a.slice(0, 6)}…${a.slice(-4)}`);

function arrange(snap = calm) {
  if (!W) return;
  const gs = clue === "none" ? ws.map((w) => [w]) : groups(ws, clue), put = place(gs, W, H, radius() * 2.5, random(at * 10 + clue.length), 10);
  clump = []; gs.forEach((g) => g.forEach((w) => { clump[w.i] = g.map((x) => x.i); }));
  for (const [i, [x, y, hx, hy]] of put) { const s = spots[i]; Object.assign(s, { tx: x, ty: y, hub: hx === null ? null : [hx, hy] }); if (snap) { s.x = x; s.y = y; } }
}
function deal() {
  ws = open(rounds[order[at % order.length]]); spots = ws.map(() => ({ x: W / 2, y: H / 2, vx: 0, vy: 0 }));
  marked = new Set(); state = "ready"; left = 60; hover = -1; after.hidden = true; start.hidden = false; done.hidden = true;
  clock.textContent = 60; $(".level").textContent = `Round ${at + 1}. ${rounds[order[at % order.length]].level} farm.`;
  pick("none"); arrange(); view.redraw();
}
function pick(c) { clue = c; $$(".tab").forEach((t) => t.setAttribute("aria-pressed", t.dataset.clue === c)); arrange(); view.redraw(); }

const view = stage(board, (ctx, w, h, dt) => {
  const r = radius(), over = state === "over";
  pulse += dt;
  if (state === "live") { left -= dt; clock.textContent = Math.max(0, Math.ceil(left)); if (left <= 0) finish(); }
  for (const s of spots) { s.vx += ((s.tx - s.x) * 60 - s.vx * 12) * dt; s.vy += ((s.ty - s.y) * 60 - s.vy * 12) * dt; s.x += s.vx * dt; s.y += s.vy * dt; if (calm) { s.x = s.tx; s.y = s.ty; } }
  ctx.strokeStyle = FOG; ctx.globalAlpha = 0.45; ctx.lineWidth = 1.5; ctx.beginPath(); for (const s of spots) if (s.hub) { ctx.moveTo(...s.hub); ctx.lineTo(s.x, s.y); } ctx.stroke(); ctx.globalAlpha = 1;
  spots.forEach((s, i) => {
    const m = marked.has(i), near = hover >= 0 && clump[hover]?.includes(i);
    dot(ctx, s.x, s.y, r, over ? (ws[i].bot ? CORAL : LIGHT) : m ? CORAL : LIGHT);
    if (over && ws[i].kind === 1) dot(ctx, s.x, s.y, r * 0.45, INK);
    if (over && m) ring(ctx, s.x, s.y, r + 4, LIME, 3);
    if (near && !over) ring(ctx, s.x, s.y, r + (i === hover ? 5 : 3), i === hover ? LIME : FOG, i === hover ? 3 : 1.5);
  });
}, { resize: (w, h) => { W = w; H = h; arrange(true); } });

function find(e) { const b = board.getBoundingClientRect(), x = e.clientX - b.left, y = e.clientY - b.top, reach = Math.max(22, radius() * 1.6); let best = -1, d = reach; spots.forEach((s, i) => { const q = Math.hypot(s.x - x, s.y - y); if (q < d) { d = q; best = i; } }); return best; }
function describe(i) {
  if (i === hover) return;
  hover = i; if (i < 0) return view.redraw();
  const w = ws[i], first = w.txs.filter((t) => t.src === w.name && t.program !== "system").slice(0, 4), rows = [["Paid by", w.funder ? short(w.funder) : "unknown"], ["First payment", w.amount.toFixed(3)], ["Started at slot", (w.firstSlot ?? 0).toLocaleString("en-US")]];
  info.replaceChildren(el("b", { textContent: short(w.name) }), el("dl", {}, ...rows.flatMap(([a, b]) => [el("dt", { textContent: a }), el("dd", { textContent: b })])), el("p", { className: "soft", textContent: first.map((t) => `${t.action.replace("_", " ")} on ${t.program}`).join(", ") }));
  view.redraw();
}
function mark(i, whole) {
  if (i < 0 || state === "over") return;
  if (state === "ready") begin();
  const set = whole ? clump[i] : [i], on = !marked.has(i);
  set.forEach((k) => (on ? marked.add(k) : marked.delete(k)));
  view.redraw();
}
function begin() { state = "live"; start.hidden = true; done.hidden = false; }
board.addEventListener("pointermove", (e) => { if (e.pointerType === "mouse") describe(find(e)); });
board.addEventListener("pointerdown", (e) => { const i = find(e); describe(i); mark(i, i >= 0 && clump[i].length > 1 && !marked.has(i)); });
board.addEventListener("keydown", (e) => {
  const go = { ArrowRight: [1, 0], ArrowLeft: [-1, 0], ArrowDown: [0, 1], ArrowUp: [0, -1] }[e.key];
  if (go) {
    e.preventDefault();
    if (hover < 0) return describe(0);
    const a = spots[hover]; let best = hover, d = Infinity;
    spots.forEach((s, i) => { const x = s.tx - a.tx, y = s.ty - a.ty, f = x * go[0] + y * go[1], side = Math.abs(x * go[1] + y * go[0]); if (f > 1 && f + side * 2 < d) { d = f + side * 2; best = i; } });
    describe(best);
  } else if (e.key === "Enter" || e.key === " ") { e.preventDefault(); mark(hover, false); } else if (e.key.toLowerCase() === "g") mark(hover, true);
});
$$(".tab").forEach((t) => t.addEventListener("click", () => { if (state === "ready" && t.dataset.clue !== "none") begin(); pick(t.dataset.clue); }));
start.addEventListener("click", () => { begin(); if (clue === "none") pick("fund"); });
done.addEventListener("click", () => finish());
setInterval(() => { if (calm && state === "live") { left -= 1; clock.textContent = Math.max(0, left); if (left <= 0) finish(); } }, 1000);

const grade = (says) => { const bots = ws.filter((w) => w.bot), people = ws.filter((w) => !w.bot); return { hit: bots.filter(says).length, bots: bots.length, wrong: people.filter(says).length, people: people.length }; };
const points = (g) => Math.round(100 * Math.max(0, g.hit / g.bots - g.wrong / g.people));
let last = null;
function finish() {
  state = "over"; done.hidden = true;
  const you = grade((w) => marked.has(w.i)), model = grade((w) => w.p >= 0.5), a = points(you), b = points(model), fam = ws.filter((w) => w.kind === 1 && marked.has(w.i)).length;
  last = { a, b, you, round: at + 1, level: rounds[order[at % order.length]].level };
  $(".verdict").textContent = a > b ? "You beat the open miner." : a === b ? "Dead even with the open miner." : "The open miner wins this one.";
  $(".verdict-more").textContent = `You caught ${you.hit} of ${you.bots} farm wallets and marked ${you.wrong} of ${you.people} people by mistake${fam ? `, ${fam} of them in a family that shares a payer` : ""}. The miner caught ${model.hit} and wrongly marked ${model.wrong}.`;
  $(".result").replaceChildren(...[["Your score", a], ["Open miner", b], ["Seconds left", Math.max(0, Math.ceil(left))]].map(([k, v]) => el("div", {}, el("b", { textContent: v }), el("span", { textContent: k }))));
  info.replaceChildren(el("b", { textContent: "The answer" }), el("p", { textContent: "Coral wallets are the farm. A dot inside means family. Lime rings are your marks." }));
  after.hidden = false; view.redraw(); after.scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "nearest" });
}
$(".again").addEventListener("click", () => { at++; deal(); board.scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "center" }); });
$(".share").addEventListener("click", () => {
  const c = el("canvas", { width: 1200, height: 675 }), x = c.getContext("2d"), rnd = random(at + 3);
  x.fillStyle = LIME; x.fillRect(0, 0, 1200, 675);
  for (let i = 0; i < 40; i++) dot(x, 700 + rnd() * 460, 50 + rnd() * 575, 7, INK);
  for (let i = 0; i < last.you.hit; i++) { const q = i * 2.39996, r = 27 * Math.sqrt(i); dot(x, 930 + Math.cos(q) * r, 330 + Math.sin(q) * r, 19, CORAL); }
  x.fillStyle = INK; x.font = "700 84px 'Space Grotesk'"; x.fillText("I caught", 70, 190); x.fillText(`${last.you.hit} of ${last.you.bots}`, 70, 285); x.fillText("farm wallets", 70, 380);
  x.font = "500 32px 'Space Grotesk'"; x.fillText(`My score ${last.a}, open miner ${last.b}`, 70, 470); x.fillText("sieve.zerobots.network/play", 70, 600);
  c.toBlob((b) => { const u = URL.createObjectURL(b); el("a", { href: u, download: `catch-the-farm-round-${last.round}.png` }).click(); setTimeout(() => URL.revokeObjectURL(u), 5000); });
});
deal();
