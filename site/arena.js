import { $, calm, clamp, dot, el, load, mix, ring, stage, CORAL, FOG, LIGHT, LIME, STEEL } from "./lib/kit.js";
import { profit, why } from "./lib/arena-core.js";

const input = $("#round"), list = $(".reasons"), play = $(".play"), NAME = (m) => m.replace("_", " ").replace(/^./, (c) => c.toUpperCase());
let data = null, at = 0, pick = 0, timer = 0, now = [];

const view = stage($(".arena"), (ctx, w, h, dt) => {
  if (!data) return;
  const { miners, rounds } = data, r = rounds[at], k = calm ? 1 : 1 - Math.exp(-dt * 7), small = w < 640, base = h - (small ? 26 : 44), X = (i) => (i + 0.5) * w / miners.length;
  ctx.strokeStyle = STEEL; ctx.lineWidth = 2; ctx.beginPath(); [0, 0.5, 1].forEach((s) => { const y = mix(base, 34, s); ctx.moveTo(0, y); ctx.lineTo(w, y); }); ctx.stroke();
  ctx.font = `500 ${small ? 11 : 15}px "Space Grotesk", sans-serif`; ctx.textAlign = "center";
  miners.forEach((m, i) => {
    const s = now[i] ??= { y: 0, p: 0 }; s.y = mix(s.y, r.valid[i] ? r.skill[i] : 0, k); s.p = mix(s.p, r.weights[i], k);
    const x = X(i), y = mix(base, 34, clamp(s.y)), R = clamp(w / 60, 7, 15) + Math.sqrt(s.p) * clamp(w / 40, 10, 24);
    ctx.strokeStyle = s.p > 0.005 ? LIME : STEEL; ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(x, base); ctx.lineTo(x, y + R); ctx.stroke();
    dot(ctx, x, y, R, !r.valid[i] ? STEEL : s.p > 0.005 ? LIME : r.copy_groups.some((g) => g.includes(m)) ? CORAL : FOG);
    if (i === pick) ring(ctx, x, y, R + 5, LIGHT, 2.5);
    ctx.fillStyle = i === pick ? LIGHT : FOG; ctx.fillText(small ? i + 1 : NAME(m), x, h - 10);
  });
});

function show(r) {
  at = r; input.value = r; $("output[for=round]").textContent = r + 1;
  const { miners, rounds } = data, q = rounds[r];
  $(".arena-sum").textContent = `${q.wallets} wallets, ${q.bots} of them farmed. ${q.weights.filter((x) => x > 0.005).length || "No"} ${q.weights.filter((x) => x > 0.005).length === 1 ? "miner is" : "miners are"} being paid.`;
  list.replaceChildren(...miners.map((m, i) => {
    const b = el("button", { type: "button" }, el("b", { textContent: `${i + 1}. ${NAME(m)}` }), el("span", { textContent: `Skill ${q.skill[i].toFixed(2)}, pay ${(q.weights[i] * 100).toFixed(1)}%` }), el("span", { className: "why", textContent: why(data, r, i, NAME) }));
    b.setAttribute("aria-pressed", i === pick); b.addEventListener("click", () => { pick = i; show(at); });
    return el("li", {}, b);
  }));
  view.redraw();
}
const stop = () => { clearInterval(timer); timer = 0; play.textContent = "Play all rounds"; };
play.addEventListener("click", () => { if (!data) return; if (timer) return stop(); let r = at >= 39 ? 0 : at; play.textContent = "Pause"; timer = setInterval(() => { show(r++); if (r >= data.rounds.length) stop(); }, 450); });
input.addEventListener("input", () => { if (data) { stop(); show(+input.value); } });
$(".arena").addEventListener("click", (e) => { if (data) { pick = clamp(Math.floor(e.offsetX / e.target.clientWidth * data.miners.length), 0, data.miners.length - 1); show(at); } });

const ids = ["pool", "share", "price", "server", "fee"], money = (x) => `${x < 0 ? "-" : ""}$${Math.abs(x).toLocaleString("en-US", { maximumFractionDigits: 2 })}`;
function earn() {
  const v = ids.map((i) => Number($(`#${i}`).value)), out = $(".earn-out");
  if (v.some((x) => !Number.isFinite(x) || x < 0) || v[1] > 100) { out.textContent = "Type numbers of zero or more, and a share of at most 100."; return; }
  const p = profit(...v);
  out.textContent = `You would take in ${money(p.income)} a month and keep ${money(p.month)} after the server. ${p.days === null ? "That never pays back the registration." : p.days < 1 ? "The registration is paid back within a day." : `The registration is paid back after ${Math.ceil(p.days)} days.`} You need ${p.breakEven === null ? "a token price above zero" : `a share of ${p.breakEven > 100 ? "more than 100" : p.breakEven.toFixed(2)}%`} to cover the server.`;
}
ids.forEach((i) => $(`#${i}`).addEventListener("input", earn)); earn();

load("rounds.json").then((d) => { data = d; show(0); }).catch(() => { $(".err").textContent = "The rounds did not load. Check your connection and reload the page."; });
