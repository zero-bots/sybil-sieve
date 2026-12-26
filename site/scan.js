import { $, $$, calm, clamp, mix, stage, dot, random, el, load, root, LIME, CORAL, FOG } from "./lib/kit.js";
import { join, norm, parse, scan } from "./lib/scan-core.js";
import { amounts, busyPayers, chain, merkle, readList, split } from "./lib/airdrop.js";
import * as U from "./lib/uses.js";
import { place } from "./lib/puzzle.js";

const MAX_BYTES = 40e6, PAGE = 20, PAST = "sieve.past", drop = $(".drop"), file = $("input[type=file]"), err = $(".err"), out = $(".out"), cut = $("#cut");
const NAMES = { suspect: "Suspect", review: "Review", keep: "Fine" };
let res = [], txs = [], list = null, source = "", shown = PAGE, spots = [], W = 0, H = 0, t0 = 0, held = null, curve = [], safe = new Set(), stamp = "";
const ignore = new Set(), decided = new Map(), log = [];

const byScore = (p, at = cut.value) => (p >= at / 100 ? "suspect" : p >= at / 100 - 0.2 ? "review" : "keep");
const verdict = (r) => decided.get(r.wallet) ?? (safe.has(r.wallet) ? "keep" : byScore(r.p));
const plural = (n, s, many = `${s}s`) => `${n.toLocaleString("en-US")} ${n === 1 ? s : many}`;
const pct = (x) => `${Math.round(x * 100)}%`;
const num = (x) => x.toLocaleString("en-US", { maximumFractionDigits: x < 100 ? 2 : 0 });
const reason = (r) => ({ FUNDING_TREE: `Same payer and similar amount as ${plural(r.siblings, "wallet")}`, SAME_SCRIPT: `Same steps as ${plural(r.script, "wallet")}`, SAME_SLOT: `Started within 30 seconds of ${plural(r.slot, "wallet")}`, HUMAN_DIVERSE: r.known ? "Nothing in common with the others" : "Not in this file" })[r.reason];
const count = () => { const n = { suspect: 0, review: 0, keep: 0 }; res.forEach((r) => n[verdict(r)]++); return n; };
const lines = (box) => new Set($(box).value.split(/[\s,;]+/).filter(Boolean).map(norm));
const store = { get: () => { try { return JSON.parse(localStorage.getItem(PAST)) ?? []; } catch { return []; } }, set: (v) => { try { v ? localStorage.setItem(PAST, JSON.stringify(v)) : localStorage.removeItem(PAST); } catch { /* private window: nothing is remembered */ } } };

function fail(text) { out.hidden = true; err.textContent = text; }
function run(files) {
  err.textContent = "";
  const exports = [], claims = [], bad = [];
  let skipped = 0;
  for (const [name, text] of files) {
    const got = parse(text);
    if (!got.problems.length) { exports.push(got.txs); skipped += got.skipped; continue; }
    const wallets = readList(text);
    wallets.length ? claims.push(wallets) : bad.push(`${name}: ${got.problems.join(" ")}`);
  }
  if (bad.length) return fail(bad.join(" "));
  if (!exports.length) return fail("These files only list wallets. Add a transaction export, because the clues come from what the wallets did.");
  const typed = [...lines("#only")], all = [...claims.flat(), ...typed];
  txs = join(exports); list = all.length ? [...new Set(all)] : null;
  source = files.length === 1 ? files[0][0] : `${files.length} files`;
  ignore.clear(); decided.clear(); log.length = 0; held = null; shown = PAGE; $(".cmp").textContent = "Remember this setting, then move the slider or change an exception.";
  score(true);
  if (!res.length) return fail("No wallet in this file used an app, only plain payments. Paste the wallets you want scored, then load the file again.");
  out.hidden = false; stamp = new Date().toISOString();
  const kind = chain(res.map((r) => r.wallet)), twice = all.length - (list?.length ?? 0);
  $(".sum-more").textContent = [`${plural(txs.length, "transaction")} read from ${source}${skipped ? `, ${plural(skipped, "unreadable row")} skipped` : ""}.`,
    twice ? `${plural(twice, "repeated wallet")} removed from the claim lists.` : "", kind.name ? `${kind.name} addresses${kind.others ? `, and ${plural(kind.others, "wallet")} of another type` : ""}.` : "",
    "A small file gives weak evidence: a farm only shows when several of its wallets are included."].filter(Boolean).join(" ");
  layout(true); render(); remember();
  out.scrollIntoView({ behavior: calm ? "auto" : "smooth" });
}
function score(first) {
  res = scan(txs, list, ignore);
  if (first) payers(); else { layout(false); render(); }
}

function render() {
  const n = count(), at = curve.find((c) => c.at === Number(cut.value));
  $("output[for=cut]").textContent = `${cut.value}%`;
  $(".sum").textContent = `${n.suspect} suspect, ${n.review} to review, ${n.keep} fine`;
  if (at) { $(".caught").textContent = pct(at.caught); $(".wrong").textContent = pct(at.wrong); }
  $(".list tbody").replaceChildren(...res.slice(0, shown).map(row));
  $(".more").hidden = res.length <= shown;
  share(n); compare(); useIt(); view.redraw();
  $(".people").textContent = `${plural(res.length, "wallet")}, about ${num(new Set(U.owners(res, cut.value / 100).values()).size)} likely owners at this setting.`;
}
function row(r) {
  const v = verdict(r), pick = el("select", { ariaLabel: `Your decision for ${r.wallet}` }, ...[["", "By score"], ["keep", "Keep"], ["review", "Review later"], ["suspect", "Exclude"]].map(([value, textContent]) => el("option", { value, textContent })));
  pick.value = decided.get(r.wallet) ?? "";
  pick.addEventListener("change", () => {
    const from = verdict(r);
    pick.value ? decided.set(r.wallet, pick.value) : decided.delete(r.wallet);
    log.push({ at: new Date().toISOString(), who: $("#who").value.trim(), wallet: r.wallet, score: r.p, from, to: verdict(r), clue: reason(r) });
    render();
  });
  const answer = el("button", { className: "text", textContent: "Write a reply" });
  answer.addEventListener("click", () => reply(r));
  return el("tr", {}, el("td", { className: "mono", textContent: r.wallet }), el("td", { className: "n", textContent: pct(r.p) }), el("td", {}, el("span", { className: `pill ${v}`, textContent: safe.has(r.wallet) && !decided.has(r.wallet) ? "Exempt" : NAMES[v] })), el("td", { textContent: reason(r) }), el("td", {}, pick), el("td", {}, v === "keep" ? null : answer));
}

/* Tokens */
const part = () => ({ keep: 1, review: Number($("#part-review").value), suspect: Number($("#part-suspect").value) });
const poolText = () => $("#pool").value.replace(/[,\s_]/g, "");
const poolOk = () => /^\d{1,30}(\.\d+)?$/.test(poolText()) && Number(poolText()) > 0;
function share(n) {
  const p = part(), out = $(".pay");
  if (!poolOk()) { out.textContent = "Type the number of tokens, for example 1000000."; return; }
  const s = split(Number(poolText()), n, p), bar = (box, parts) => $(box).replaceChildren(...["keep", "review", "suspect"].map((k) => { const e = el("i", { className: k }); e.style.flexGrow = parts[k]; return e; }));
  bar(".flow.a", n); bar(".flow.b", { keep: n.keep * s.keep, review: n.review * s.review, suspect: n.suspect * s.suspect });
  out.textContent = s.keep ? `Suspect wallets would get ${num(s.farmBefore)} tokens with no filter and ${num(s.farmAfter)} with this one. A fine wallet goes from ${num(s.before)} to ${num(s.keep)}.` : "Nobody is left to pay with these settings.";
}
for (const id of ["#pool", "#part-review", "#part-suspect"]) $(id).addEventListener("input", () => share(count()));

/* Two settings side by side */
$(".hold").addEventListener("click", () => { held = { at: cut.value, was: new Map(res.map((r) => [r.wallet, verdict(r)])) }; compare(); });
function compare() {
  if (!held) return;
  let added = 0, freed = 0, other = 0;
  for (const r of res) { const a = held.was.get(r.wallet), b = verdict(r); if (a !== b) b === "suspect" ? added++ : a === "suspect" ? freed++ : other++; }
  $(".cmp").textContent = added + freed + other ? `Since the remembered ${held.at}% setting, ${plural(added, "wallet")} became suspect, ${plural(freed, "wallet")} stopped being suspect, and ${plural(other, "wallet")} moved between fine and review.` : `Remembered at ${held.at}%. Nothing has changed since then.`;
}

/* Exchanges and exceptions */
function payers() {
  const top = busyPayers(txs, res.map((r) => r.wallet)).slice(0, 8);
  $(".payers-more").textContent = top.length ? "These addresses sent the first money to several wallets. Tick the ones you know are an exchange or a bridge, and they stop counting as a shared payer." : "No single address funded five or more of these wallets.";
  if (res.length > 250 && top.some((p) => p.amounts > p.wallets / 4)) $(".payers-more").textContent += " Do this first: in a list this long, one unnamed exchange can make hundreds of strangers look linked.";
  $(".payers").replaceChildren(...top.map((p) => {
    const box = el("input", { type: "checkbox" });
    box.addEventListener("change", () => { box.checked ? ignore.add(p.payer) : ignore.delete(p.payer); score(false); });
    return el("li", {}, el("label", {}, box, el("span", {}, el("b", { className: "mono", textContent: p.payer }), el("small", { textContent: `Funded ${plural(p.wallets, "wallet")} with ${plural(p.amounts, "different amount")}` }))));
  }));
}
$("#safe").addEventListener("input", () => { safe = lines("#safe"); if (res.length) render(); });

/* What the list was for */
const badOnes = () => new Set(res.filter((r) => verdict(r) === "suspect").map((r) => r.wallet));
const USE = {
  rules: { say: "How much of the pool suspect wallets would get under each rule, before you exclude anyone.", go: () => [["Rule", "Goes to suspects"], U.rules(txs, res, cut.value / 100).map((r) => [r.rule, pct(r.farm)])] },
  referrals: { need: ["by"], say: "Add a CSV with a wallet and a referrer column.", go: (rows, o) => { const l = U.referrals(rows, o, badOnes()); return [["Referrer", "Invited", "Suspect", "Likely the same owner"], l.map((r) => [r.referrer, r.invited, r.suspect, r.self]), `${plural(l.filter((r) => r.self).length, "referrer")} of ${l.length} probably invited their own wallets.`]; } },
  votes: { need: ["choice"], maybe: "amount", say: "Add a CSV with a wallet and a choice column. A votes column is optional.", go: (rows) => { const l = U.votes(rows, badOnes()), best = (k) => [...l].sort((a, b) => b[k] - a[k])[0].choice; return [["Choice", "As counted", "Without suspects"], l.map((r) => [r.choice, num(r.before), num(r.after)]), !l.some((r) => r.after) ? "Every vote in this file came from a suspect wallet." : best("before") === best("after") ? `“${best("before")}” leads either way.` : `“${best("before")}” leads as counted. “${best("after")}” leads without the suspects.`]; } },
  season: { need: ["amount"], say: "Add a CSV with a wallet and a points column.", go: (rows) => { const l = U.season(rows, badOnes()), all = l.reduce((a, r) => a + r.points, 0), bad = l.filter((r) => !r.after).reduce((a, r) => a + r.points, 0); return [["Wallet", "Points", "Place", "Place without suspects"], l.map((r) => [r.wallet, num(r.points), r.before, r.after ?? "Suspect"]), `Suspects hold ${pct(all ? bad / all : 0)} of the points.`]; } },
  funding: { need: ["choice", "amount"], say: "Add a CSV with wallet, project and amount columns.", go: (rows, o) => [["Project", "Share of the match", "With each owner counted once"], U.funding(rows, o).map((r) => [r.choice, pct(r.before), pct(r.after)])] },
  holders: { need: ["amount"], say: "Add a CSV with a wallet and a balance column.", go: (rows, o) => { const h = U.holders(rows, o); return [["Holder", "Wallets", "Share of the balances"], h.list.map((r) => [r.wallet, r.wallets, `${(r.share * 100).toFixed(1)}%`]), `The ten largest wallets hold ${pct(h.top10)}. The ten largest likely owners hold ${pct(h.top10owners)}.`]; } },
  loops: { say: "Uses the transaction export itself. Load the transfers of one token only, because amounts of different tokens can’t be added up.", go: () => { const l = U.loops(txs); return [["One side", "Other side", "Amount that came back"], l.pairs.map((p) => [p.a, p.b, num(p.amount)]), `${pct(l.share)} of all payments only went back and forth between two addresses. Market makers do this too.`]; } } };
let extra = null, made = null;
function useIt() {
  const u = USE[$("#use").value], box = $(".use-list"), say = $(".use-more");
  $(".pick").hidden = !u.need; box.replaceChildren(); $(".use-save").hidden = true; made = null; say.textContent = u.say;
  if (!res.length || (u.need && extra === null)) return;
  let rows = [];
  if (u.need) {
    let got = U.readUse(extra, u.maybe ? [...u.need, u.maybe] : u.need);
    if (got.problem && u.maybe) got = U.readUse(extra, u.need);
    if (got.problem) { say.textContent = got.problem; return; }
    rows = got.rows;
  }
  const [head, body, note] = u.go(rows, U.owners(res, cut.value / 100));
  made = [head, ...body]; say.textContent = [note ?? u.say, body.length > 30 ? "The first 30 rows are shown. The saved table has them all." : ""].filter(Boolean).join(" ");
  box.replaceChildren(el("thead", {}, el("tr", {}, ...head.map((h) => el("th", { textContent: h })))), el("tbody", {}, ...body.slice(0, 30).map((r) => el("tr", {}, ...r.map((c) => el("td", { textContent: c, className: /^0x\w{30}/.test(c) ? "mono" : "" }))))));
  $(".use-save").hidden = !body.length;
}
$("#use").addEventListener("change", () => { extra = null; useIt(); });
$("#use-file").addEventListener("change", async (e) => { const f = e.target.files[0]; if (!f) return; if (f.size > MAX_BYTES) $(".use-more").textContent = "This file is over 40 MB, which is too much for a browser tab."; else { extra = await f.text(); useIt(); } e.target.value = ""; });
$(".use-save").addEventListener("click", () => give(`${$("#use").value}.csv`, made.map((r) => r.map((c) => cell(String(c))).join(",")).join("\n")));

/* Map */
function layout(burst) {
  if (!W || !res.length) return;
  const top = res.slice(0, 500), by = new Map();   // the map stays readable up to 500 wallets, highest scores first
  top.forEach((r, i) => { const k = r.siblings > 1 ? `f${r.funder}` : r.script > 1 && r.key ? `s${r.key}` : `w${i}`; (by.get(k) ?? by.set(k, []).get(k)).push({ i }); });
  const gap = clamp(Math.sqrt(W * H / top.length) * 0.42, 7, 24), put = place([...by.values()].sort((a, b) => b.length - a.length), W, H, gap, random(5), 12), was = new Map(spots.map((s) => [s.wallet, s]));
  spots = top.map((r, i) => { const [x, y, hx, hy] = put.get(i), old = !burst && was.get(r.wallet); return { wallet: r.wallet, x: old ? old.x : Math.random() * W, y: old ? old.y : Math.random() * H, tx: x, ty: y, hub: hx === null ? null : [hx, hy], r: gap * 0.38 }; });
  if (calm) spots.forEach((s) => { s.x = s.tx; s.y = s.ty; });
  t0 = 0;
}
const view = stage($(".scanview"), (ctx, w, h, dt) => {
  t0 += dt;
  const k = calm ? 1 : 1 - Math.exp(-dt * 4), a = calm ? 1 : clamp(t0 - 0.6);
  spots.forEach((s) => { s.x = mix(s.x, s.tx, k); s.y = mix(s.y, s.ty, k); });
  ctx.strokeStyle = FOG; ctx.globalAlpha = a * 0.5; ctx.beginPath(); spots.forEach((s) => { if (s.hub) { ctx.moveTo(...s.hub); ctx.lineTo(s.x, s.y); } }); ctx.stroke(); ctx.globalAlpha = 1;
  spots.forEach((s, i) => { const v = verdict(res[i]); dot(ctx, s.x, s.y, s.r, v === "suspect" ? CORAL : v === "review" ? "#F2F4F7" : LIME); });
}, { resize: (w, h) => { W = w; H = h; layout(false); } });

/* Past scans: totals only, no address is stored */
function remember() {
  const n = count();
  store.set([{ name: source, at: stamp, cut: cut.value, ...n }, ...store.get()].slice(0, 8));
}
function past() {
  const all = store.get();
  $(".past").hidden = !all.length;
  $(".past ul").replaceChildren(...all.map((p) => el("li", {}, el("b", { textContent: p.name }), el("span", { textContent: `${new Date(p.at).toLocaleString("en-US", { dateStyle: "medium", timeStyle: "short" })}. ${p.suspect} suspect, ${p.review} to review, ${p.keep} fine at ${p.cut}%` }))));
}
$(".forget").addEventListener("click", () => { store.set(null); past(); });

/* Files in */
async function take(files) {
  files = [...files];
  if (!files.length) return;
  if (files.reduce((n, f) => n + f.size, 0) > MAX_BYTES) { err.textContent = "These files are over 40 MB together, which is too much for a browser tab. Scan them in parts."; return; }
  run(await Promise.all(files.map(async (f) => [f.name, await f.text()]))); file.value = "";
}
file.addEventListener("change", () => take(file.files));
for (const t of ["dragover", "dragleave", "drop"]) drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.toggle("over", t === "dragover"); if (t === "drop") take(e.dataTransfer.files); });
drop.tabIndex = 0; drop.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); file.click(); } });
$(".sample").addEventListener("click", async () => { try { const r = await fetch(`${root}data/sample.csv`); if (!r.ok) throw 0; run([["the invented sample file", await r.text()]]); } catch { err.textContent = "The sample did not load. Check your connection and try again."; } });
$(".with-list").addEventListener("click", (e) => { const b = $(".listbox"); b.hidden = !b.hidden; e.target.setAttribute("aria-expanded", !b.hidden); if (!b.hidden) $("#only").focus(); });
cut.addEventListener("input", render);
$(".more").addEventListener("click", () => { shown += 200; render(); });

/* Files out */
const cell = (s) => `"${(/^[=+\-@\t]/.test(s) ? `'${s}` : s).replace(/"/g, '""')}"`;   // a spreadsheet must not run a cell from the file
function give(name, body, type = "text/csv") {
  const u = URL.createObjectURL(body instanceof Blob ? body : new Blob([body], { type }));
  el("a", { href: u, download: `wallet-scan-${name}` }).click(); setTimeout(() => URL.revokeObjectURL(u), 5000);
}
const sheet = (rows) => ["wallet,score,verdict,decided_by,main_clue,similar_funding,similar_steps,similar_start", ...rows.map((r) => [cell(r.wallet), r.p, NAMES[verdict(r)].toLowerCase(), decided.has(r.wallet) ? "person" : safe.has(r.wallet) ? "exempt" : "score", cell(reason(r)), r.siblings, r.script, r.slot].join(","))].join("\n");
$(".save").addEventListener("click", () => give("all.csv", sheet(res)));
$$(".one").forEach((b) => b.addEventListener("click", () => give(`${NAMES[b.dataset.v].toLowerCase()}.csv`, sheet(res.filter((r) => verdict(r) === b.dataset.v)))));
$(".log").addEventListener("click", (e) => {
  if (!log.length) { e.target.textContent = "No decisions yet"; setTimeout(() => { e.target.textContent = "Decision log"; }, 2500); return; }
  give("decisions.csv", ["time_utc,decided_by,wallet,score,from,to,main_clue", ...log.map((l) => [l.at, cell(l.who), cell(l.wallet), l.score, NAMES[l.from].toLowerCase(), NAMES[l.to].toLowerCase(), cell(l.clue)].join(","))].join("\n"));
});
$(".merkle").addEventListener("click", () => {
  const say = $(".tree-more"), dec = Number($("#decimals").value), evm = res.filter((r) => /^0x[0-9a-f]{40}$/.test(r.wallet));
  if (!poolOk() || !Number.isInteger(dec) || dec < 0 || dec > 36) { say.textContent = "Type a token amount above and a whole number of decimals from 0 to 36."; return; }
  if (evm.length < res.length) { say.textContent = `${plural(res.length - evm.length, "wallet has", "wallets have")} no EVM address, so a claim contract could not pay them. Score only EVM wallets first.`; return; }
  const rows = amounts(poolText(), dec, evm.map((r) => ({ wallet: r.wallet, verdict: verdict(r) })), part());
  if (!rows.length) { say.textContent = "Nobody is left to pay with these settings."; return; }
  const tree = merkle(rows);
  give("merkle.json", JSON.stringify(tree), "application/json");
  say.textContent = `${plural(rows.length, "wallet")} in the tree. Root: ${tree.tree[0]}. The file opens with OpenZeppelin’s StandardMerkleTree.`;
});

$(".queue").addEventListener("click", (e) => {
  const names = $("#people").value.split(",").map((s) => s.trim()).filter(Boolean), todo = res.filter((r) => verdict(r) === "review");
  if (!names.length || !todo.length) { e.target.textContent = names.length ? "Nothing to review" : "Type the names first"; setTimeout(() => { e.target.textContent = "Share out the review list"; }, 2500); return; }
  give("review-queue.csv", ["reviewer,wallet,score,main_clue,decision,note", ...todo.map((r, i) => [cell(names[i % names.length]), cell(r.wallet), r.p, cell(reason(r)), "", ""].join(","))].join("\n"));
});
$(".public").addEventListener("click", () => {
  const n = count(), at = curve.find((c) => c.at === Number(cut.value)), why = {};
  res.filter((r) => verdict(r) === "suspect").forEach((r) => { const k = decided.has(r.wallet) ? "Marked by a person" : { FUNDING_TREE: "Shared payer and similar amount", SAME_SCRIPT: "Same steps as other wallets", SAME_SLOT: "Started at the same moment" }[r.reason] ?? "Other"; why[k] = (why[k] ?? 0) + 1; });
  const line = ([a, b]) => `<tr><th>${a}</th><td>${b}</td></tr>`, part = (a) => `<table>${a.map(line).join("")}</table>`;
  give("public-summary.html", `<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>How we checked the wallet list</title><style>body{font:18px/1.5 system-ui,sans-serif;max-width:680px;margin:48px auto;padding:0 20px;background:#F5F8EC;color:#0B0D10}table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:10px 0;border-bottom:1px solid #0B0D1030}td{text-align:right}</style><h1>How we checked the wallet list</h1><p>Checked on ${stamp.slice(0, 10)}. This page holds totals only and names no wallet.</p>${part([["Wallets checked", num(res.length)], ["Kept", num(n.keep)], ["Still being reviewed", num(n.review)], ["Held back", num(n.suspect)], ["Changed by a person", num(new Set(log.map((l) => l.wallet)).size)]])}<h2>Why wallets were held back</h2>${part(Object.entries(why))}<h2>How often the check is wrong</h2><p>${at ? `On 30,000 real wallets from an earlier airdrop, this setting caught ${pct(at.caught)} of the wallets that team removed and wrongly flagged ${pct(at.wrong)} of those it kept.` : "The check makes mistakes."} If your wallet was held back, write to us and a person will look at it.</p></html>`, "text/html");
});

/* Report and image: totals only */
$(".report").addEventListener("click", () => {
  const n = count(), at = curve.find((c) => c.at === Number(cut.value)), p = part(), s = poolOk() ? split(Number(poolText()), n, p) : null, people = new Set(log.map((l) => l.wallet)).size;
  const line = (a, b) => el("tr", {}, el("th", { textContent: a }), el("td", { textContent: b }));
  $(".print").replaceChildren(el("h1", { textContent: "Wallet review report" }), el("p", { textContent: `Made on ${stamp.slice(0, 16).replace("T", " ")} UTC. No wallet address is included.` }),
    el("table", {}, ...[["Wallets scored", num(res.length)], ["Transactions read", num(txs.length)], ["Suspect", `${n.suspect} (${pct(n.suspect / res.length)})`], ["To review", `${n.review} (${pct(n.review / res.length)})`], ["Fine", `${n.keep} (${pct(n.keep / res.length)})`],
      ["Suspect from", `${cut.value}%`], ["Wallets exempted", num(res.filter((r) => safe.has(r.wallet)).length)], ["Payers treated as an exchange", num(ignore.size)], ["Wallets decided by a person", num(people)],
      ...(s ? [["Share for a review wallet", pct(p.review)], ["Share for a suspect wallet", pct(p.suspect)], ["Tokens to suspect wallets", `${num(s.farmBefore)} with no filter, ${num(s.farmAfter)} with this one`]] : [])].map((x) => line(...x))),
    el("h2", { textContent: "How the score works" }), el("p", { textContent: "Every wallet gets a chance from 0 to 100% based on three clues: a shared payer with a similar amount, the same steps in apps, and a start at the same moment as others." }),
    el("h2", { textContent: "How often it is wrong" }), el("p", { textContent: at ? `On 30,000 real wallets from the Hop airdrop, this setting caught ${pct(at.caught)} of the wallets Hop removed and wrongly flagged ${pct(at.wrong)} of those it kept. A person should check a wallet before it is excluded.` : "A person should check a wallet before it is excluded." }));
  print();
});
$(".card").addEventListener("click", async () => {
  const n = count(), c = el("canvas", { width: 1200, height: 630 }), x = c.getContext("2d"), logo = new Image(), font = (px, w = 700) => { x.font = `${w} ${px}px "Space Grotesk", sans-serif`; };
  logo.src = `${root}assets/mark-512.png`; await Promise.all([logo.decode(), document.fonts.ready]);
  x.fillStyle = LIME; x.fillRect(0, 0, 1200, 630); x.drawImage(logo, 64, 56, 56, 56); x.fillStyle = "#0B0D10"; font(52); x.fillText($(".brand").textContent.trim(), 128, 102);
  font(168); x.fillText(pct(n.suspect / res.length), 56, 330); font(44, 500); x.fillText("of this wallet list", 64, 404); x.fillText("looks like wallet farms", 64, 458);
  font(24, 500); x.fillText(`${num(res.length)} wallets checked. A score is a reason to look, not proof.`, 64, 562);
  const side = Math.ceil(Math.sqrt(100)), farm = Math.round((n.suspect / res.length) * 100);
  for (let i = 0; i < 100; i++) { const px = 720 + (i % side) * 42, py = 120 + Math.floor(i / side) * 42; dot(x, px, py, 15, i < farm ? CORAL : "#0B0D10"); }
  c.toBlob((b) => give("card.png", b));
});

/* Reply to an appeal */
const box = $(".reply"), WHY = {
  FUNDING_TREE: ["the first payment into your wallet came from the same address, and was about the same amount, as payments into other wallets on the list", "If that address is an exchange, a friend, an employer or a family member, tell us which. A withdrawal receipt is enough."],
  SAME_SCRIPT: ["your wallet used the same apps in nearly the same way as other wallets on the list", "If you followed a public guide or quest, send us the link. Anything your wallet did elsewhere also helps."],
  SAME_SLOT: ["your wallet started within seconds of other wallets on the list", "If you joined through an event or a launch, tell us which one."],
  HUMAN_DIVERSE: ["a member of our team marked it by hand", "Tell us anything that shows how you use this wallet."] };
function reply(r) {
  const [why, how] = WHY[r.reason];
  $("textarea", box).value = `Hello,\n\nThank you for writing about ${r.wallet}.\n\nWe held it back because ${why}. This is a sign we check, not proof that you did something wrong, and the check does make mistakes.\n\n${how} You can also sign a message with the wallet to show it is yours. Never send anyone your seed phrase or private key.\n\nA person will read your answer and look at the wallet again.`;
  box.showModal(); $("textarea", box).setSelectionRange(0, 0); $("textarea", box).scrollTop = 0;
}
$(".shut", box).addEventListener("click", () => box.close());
$(".copy", box).addEventListener("click", async (e) => { try { await navigator.clipboard.writeText($("textarea", box).value); e.target.textContent = "Copied"; } catch { $("textarea", box).select(); e.target.textContent = "Press Ctrl+C to copy"; } setTimeout(() => { e.target.textContent = "Copy the reply"; }, 2500); });

past();
load("hop.json").then((h) => { curve = h.curve; if (res.length) render(); }).catch(() => { $(".odds").hidden = true; });
