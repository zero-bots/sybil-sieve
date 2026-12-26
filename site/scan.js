import { $, calm, clamp, mix, stage, dot, random, el, root, LIME, CORAL, FOG } from "./lib/kit.js";
import { parse, scan } from "./lib/scan-core.js";
import { place } from "./lib/puzzle.js";

const MAX_BYTES = 40e6, PAGE = 100, drop = $(".drop"), file = $("input[type=file]"), err = $(".err"), out = $(".out"), cut = $("#cut");
let res = [], shown = PAGE, spots = [], W = 0, H = 0, t0 = 0;
const verdict = (p) => (p >= cut.value / 100 ? "suspect" : p >= cut.value / 100 - 0.2 ? "review" : "keep");
const plural = (n, s) => `${n.toLocaleString("en-US")} ${s}${n === 1 ? "" : "s"}`;
const reason = (r) => ({ FUNDING_TREE: `Same payer and similar amount as ${plural(r.siblings, "wallet")}`, SAME_SCRIPT: `Same steps as ${plural(r.script, "wallet")}`, SAME_SLOT: `Started within 30 seconds of ${plural(r.slot, "wallet")}`, HUMAN_DIVERSE: r.known ? "Nothing in common with the others" : "Not in this file" })[r.reason];

function run(text, name) {
  err.textContent = "";
  const { txs, skipped, problems } = parse(text);
  if (problems.length) { out.hidden = true; err.textContent = problems.join(" "); return; }
  const only = $("#only").value.split(/[\s,]+/).filter(Boolean);
  res = scan(txs, only.length ? only : null);
  if (!res.length) { out.hidden = true; err.textContent = "No wallet in this file used an app, only plain payments. Paste the wallets you want scored, then load the file again."; return; }
  shown = PAGE; out.hidden = false;
  $(".sum-more").textContent = `${plural(txs.length, "transaction")} read from ${name}${skipped ? `, ${plural(skipped, "unreadable row")} skipped` : ""}. A small file gives weak evidence: a farm only shows when several of its wallets are included.`;
  layout(true); render(); out.scrollIntoView({ behavior: calm ? "auto" : "smooth" });
}
function render() {
  $("output[for=cut]").textContent = `${cut.value}%`;
  const n = { suspect: 0, review: 0, keep: 0 }; res.forEach((r) => n[verdict(r.p)]++);
  $(".sum").textContent = `${n.suspect} suspect, ${n.review} to review, ${n.keep} fine`;
  $("tbody").replaceChildren(...res.slice(0, shown).map((r) => { const v = verdict(r.p); return el("tr", {}, el("td", { className: "mono", textContent: r.wallet }), el("td", { className: "n", textContent: `${Math.round(r.p * 100)}%` }), el("td", {}, el("span", { className: `pill ${v}`, textContent: v[0].toUpperCase() + v.slice(1) })), el("td", { textContent: reason(r) })); }));
  $(".more").hidden = res.length <= shown;
  view.redraw();
}
function layout(burst) {
  if (!W || !res.length) return;
  const top = res.slice(0, 500), by = new Map();   // the map stays readable up to 500 wallets, highest scores first
  top.forEach((r, i) => { const k = r.siblings > 1 ? `f${r.funder}` : r.script > 1 && r.key ? `s${r.key}` : `w${i}`; (by.get(k) ?? by.set(k, []).get(k)).push({ i }); });
  const gap = clamp(Math.sqrt(W * H / top.length) * 0.42, 7, 24), put = place([...by.values()].sort((a, b) => b.length - a.length), W, H, gap, random(5), 12);
  spots = top.map((r, i) => { const [x, y, hx, hy] = put.get(i), old = !burst && spots[i]; return { x: old ? old.x : Math.random() * W, y: old ? old.y : Math.random() * H, tx: x, ty: y, hub: hx === null ? null : [hx, hy], r: gap * 0.38 }; });
  if (calm) spots.forEach((s) => { s.x = s.tx; s.y = s.ty; });
  t0 = 0;
}
const view = stage($(".scanview"), (ctx, w, h, dt) => {
  t0 += dt;
  const k = calm ? 1 : 1 - Math.exp(-dt * 4), a = calm ? 1 : clamp(t0 - 0.6);
  spots.forEach((s) => { s.x = mix(s.x, s.tx, k); s.y = mix(s.y, s.ty, k); });
  ctx.strokeStyle = FOG; ctx.globalAlpha = a * 0.5; ctx.beginPath(); spots.forEach((s) => { if (s.hub) { ctx.moveTo(...s.hub); ctx.lineTo(s.x, s.y); } }); ctx.stroke(); ctx.globalAlpha = 1;
  spots.forEach((s, i) => { const v = verdict(res[i].p); dot(ctx, s.x, s.y, s.r, v === "suspect" ? CORAL : v === "review" ? "#F2F4F7" : LIME); });
}, { resize: (w, h) => { W = w; H = h; layout(false); } });

async function take(f) {
  if (!f) return;
  if (f.size > MAX_BYTES) { err.textContent = "This file is over 40 MB, which is too much for a browser tab. Split it and scan the parts."; return; }
  run(await f.text(), f.name); file.value = "";
}
file.addEventListener("change", () => take(file.files[0]));
for (const t of ["dragover", "dragleave", "drop"]) drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.toggle("over", t === "dragover"); if (t === "drop") take(e.dataTransfer.files[0]); });
drop.tabIndex = 0; drop.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); file.click(); } });
$(".sample").addEventListener("click", async () => { try { const r = await fetch(`${root}data/sample.csv`); if (!r.ok) throw 0; run(await r.text(), "the invented sample file"); } catch { err.textContent = "The sample did not load. Check your connection and try again."; } });
$(".with-list").addEventListener("click", (e) => { const b = $(".listbox"); b.hidden = !b.hidden; e.target.setAttribute("aria-expanded", !b.hidden); if (!b.hidden) $("#only").focus(); });
cut.addEventListener("input", render);
$(".more").addEventListener("click", () => { shown += 400; render(); });
const safe = (s) => `"${(/^[=+\-@\t]/.test(s) ? `'${s}` : s).replace(/"/g, '""')}"`;   // a spreadsheet must not run a cell from the file
$(".save").addEventListener("click", () => {
  const csv = ["wallet,score,verdict,main_clue,similar_funding,similar_steps,similar_start", ...res.map((r) => [safe(r.wallet), r.p, verdict(r.p), safe(reason(r)), r.siblings, r.script, r.slot].join(","))].join("\n");
  const u = URL.createObjectURL(new Blob([csv], { type: "text/csv" })); el("a", { href: u, download: "sybil-sieve-results.csv" }).click(); setTimeout(() => URL.revokeObjectURL(u), 5000);
});
$(".suspects").addEventListener("click", async (e) => {
  const list = res.filter((r) => verdict(r.p) === "suspect").map((r) => r.wallet);
  try { await navigator.clipboard.writeText(list.join("\n")); e.target.textContent = `Copied ${plural(list.length, "address").replace("addresss", "addresses")}`; } catch { e.target.textContent = "Copy was blocked. Use the download."; }
  setTimeout(() => { e.target.textContent = "Copy suspect addresses"; }, 2500);
});
