import { $, calm, clamp, dot, el, load, mix, CORAL, FOG, LIGHT, LIME, STEEL, stage } from "./lib/kit.js";
const pct = (x) => `${Math.round(x * 100)}%`, NET = { local: "A local practice chain on our own computer", test: "Bittensor testnet", finney: "Bittensor mainnet" };
let d = null, at = 0, grow = calm ? 1 : 0;
const xs = (w) => (i) => 14 + (w - 28) * (d.rounds.length < 2 ? 0.5 : i / (d.rounds.length - 1));
const view = stage($(".live-chart"), (ctx, w, h, dt) => {
  if (!d) return;
  grow = calm ? 1 : Math.min(1, grow + dt * 0.9);
  const X = xs(w), Y = (v) => mix(h - 30, 18, v), n = d.rounds.length, upto = grow * (n - 1);
  ctx.strokeStyle = STEEL; ctx.lineWidth = 2; ctx.beginPath(); for (const v of [0, 0.5, 1]) { ctx.moveTo(0, Y(v)); ctx.lineTo(w, Y(v)); } ctx.moveTo(X(at), Y(0)); ctx.lineTo(X(at), Y(1)); ctx.stroke();
  for (const [key, color] of [["wrong", CORAL], ["caught", LIME]]) {
    ctx.strokeStyle = color; ctx.lineWidth = 4; ctx.lineJoin = "round"; ctx.beginPath(); let pen = false;
    d.rounds.forEach((r, i) => { if (i > upto || r[key] == null) { pen = pen && r[key] != null; return; } pen ? ctx.lineTo(X(i), Y(r[key])) : ctx.moveTo(X(i), Y(r[key])); pen = true; }); ctx.stroke();
    if (d.rounds[at][key] != null) { dot(ctx, X(at), Y(d.rounds[at][key]), 9, LIGHT); dot(ctx, X(at), Y(d.rounds[at][key]), 6, color); }
  }
  ctx.fillStyle = FOG; ctx.font = '500 14px "Space Grotesk", sans-serif'; ctx.textAlign = "left"; ctx.fillText(`Round ${d.rounds[0].round}`, 4, h - 6); ctx.textAlign = "right"; ctx.fillText(`Round ${d.rounds[n - 1].round}`, w - 4, h - 6);
});
function show(i) {
  at = i; const r = d.rounds[i];
  $(".caught").textContent = r.caught == null ? "No answer" : pct(r.caught); $(".wrong").textContent = r.wrong == null ? "No answer" : pct(r.wrong);
  $(".live-note").textContent = `Round ${r.round}, block ${r.block.toLocaleString("en-US")}: ${r.wallets} wallets, ${r.farmed} of them farmed, ${r.answered} of ${r.miners} miners answered. Both numbers belong to the best paid miner, at a cut-off of 50%. Tap the chart to choose a round.`;
  view.redraw();
}
$(".live-chart").addEventListener("click", (e) => { if (d) show(clamp(Math.round((e.offsetX - 14) / (e.target.clientWidth - 28) * (d.rounds.length - 1)), 0, d.rounds.length - 1)); });
try {
  d = await load("live.json");
  $(".live-where").textContent = `${NET[d.network]}${d.netuid == null ? "" : `, NetUID ${d.netuid}`}. ${d.total_rounds} rounds, blocks ${d.first_block.toLocaleString("en-US")} to ${d.last_block.toLocaleString("en-US")}.${d.network === "local" ? ` The wallets are invented, so we know every right answer.${d.generator === 1 ? " These rounds used our first set of questions, which was too easy: farms gave themselves away by starting early. Expect lower numbers from now on." : ""} The testnet run will appear here when we have a NetUID.` : ` All ${d.rounds[0].miners} miners and the validator are ours. The questions are invented wallets, so we know every right answer.`}`;
  if (d.flagged) { const one = (x) => `${(x * 100).toFixed(1)}%`, share = (k) => one(d.flagged[k][0] / d.flagged[k][1]); $(".live-why").textContent = `Who gets flagged by mistake over all rounds: ${share("company")} of wallets paid by the same company and ${share("club")} of club members, but only ${share("human")} of people on their own. The ranking stays good: a farm wallet scored higher than an honest one ${one(d.rounds.reduce((s, r) => s + (r.auc ?? 0.5), 0) / d.rounds.length)} of the time. Teaching a miner to tell companies and clubs from farms is the open job.`; }
  $(".live-more tbody").append(...d.weights.slice().reverse().map((s) => el("tr", {}, el("td", { textContent: s.round }), el("td", { textContent: s.block.toLocaleString("en-US") }), el("td", { textContent: Object.entries(s.pay).map(([h, w]) => `${h.slice(0, 6)}… ${(w * 100).toFixed(1)}%`).join(", ") || "Nothing yet" }))));
  $(".anchor").textContent = d.anchor ?? "not used in this run"; show(d.rounds.length - 1);
} catch { $(".live-where").textContent = ""; $(".err").textContent = "The rounds could not be loaded. Reload the page to try again."; }
