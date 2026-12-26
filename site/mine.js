import { $, calm, el } from "./lib/kit.js";
import { join, norm, parse } from "./lib/scan-core.js";
import { dust, links } from "./lib/mine-core.js";

const SAY = { direct: ["One paid the other.", "I moved my own money between them."], payer: ["Their first money came from the same address, in a similar amount.", "I funded both from the same account."], "payer-only": ["Their first money came from the same address, in different amounts.", "I funded both from the same account. If it is an exchange, many strangers share it too."],
  steps: ["They did nearly the same things in the same apps.", "I used the same apps with both."], moment: ["They started within a minute of each other.", "I set them up together."], exit: ["Both sent money to the same address.", "I send what is left to one place, for example my exchange account."] };
const drop = $(".drop"), file = $("input[type=file]"), err = $(".err"), own = $("#own"), short = (a) => `${a.slice(0, 6)}…${a.slice(-4)}`;
let txs = [];

async function take(files) {
  err.textContent = ""; const got = [], bad = [];
  if ([...files].reduce((n, f) => n + f.size, 0) > 40e6) { err.textContent = "These files are over 40 MB together. Export a shorter period."; return; }
  for (const f of files) { const p = parse(await f.text()); p.problems.length ? bad.push(`${f.name}: ${p.problems.join(" ")}`) : got.push(p.txs); }
  file.value = "";
  if (bad.length) { err.textContent = bad.join(" "); return; }
  if (!got.length) return;
  txs = join([txs, ...got]);
  if (!own.value.trim()) own.value = got.map((g) => { const n = new Map(); g.forEach((t) => [t.src, t.dst].forEach((a) => n.set(a, (n.get(a) ?? 0) + 1))); return [...n].sort((a, b) => b[1] - a[1])[0]?.[0]; }).filter((w, i, a) => w && a.indexOf(w) === i).join("\n");
  check();
}
function check() {
  const ws = [...new Set(own.value.split(/[\s,;]+/).filter(Boolean).map(norm))]; err.textContent = "";
  if (!txs.length) { err.textContent = "Add a transaction export first."; return; }
  if (ws.length < 2) { err.textContent = "Type at least two of your wallets. One wallet alone has nothing to be linked to."; return; }
  if (ws.length > 200) { err.textContent = "That is more than 200 wallets. Use the list scanner for a list this long."; return; }
  const seen = new Set(txs.flatMap((t) => [t.src, t.dst])), gone = ws.filter((w) => !seen.has(w)), pairs = links(txs, ws), tiny = dust(txs, ws), strong = pairs.filter((p) => p.why.length > 1 || !["payer-only", "exit"].includes(p.why[0]));
  $(".mine-sum").textContent = !pairs.length ? "Nothing in these files links your wallets." : strong.length ? `${strong.length === 1 ? "One pair of wallets looks" : `${strong.length} pairs of wallets look`} linked.` : "Only weak links between your wallets.";
  $(".mine-more").textContent = `${gone.length ? `${gone.length === 1 ? "One wallet is" : `${gone.length} wallets are`} not in the files you added. ` : ""}${pairs.length ? "This is what a checker would write down, and what you could answer if it is true." : "They have different payers, different habits and different start times."}`;
  $(".links").replaceChildren(...pairs.slice(0, 30).map((p) => el("li", { className: "panel" }, el("h3", { className: "mono", textContent: `${short(p.a)} and ${short(p.b)}` }), ...p.why.map((k) => el("p", {}, el("b", { textContent: SAY[k][0] }), ` ${SAY[k][1]}`)))));
  $(".dust").hidden = !tiny.length; $(".dusts").replaceChildren(...tiny.slice(0, 20).map((d) => el("li", { textContent: `${short(d.wallet)} got ${d.amount} from ${short(d.from)}` })));
  $(".letter").value = `Hello,\n\nI own these wallets and I want to tell you before you check the list:\n${ws.join("\n")}\n\nPlease count them as one person. I can sign a message with each of them to show they are mine.\n\nThank you.`;
  $(".mine-out").hidden = false; $(".mine-out").scrollIntoView({ behavior: calm ? "auto" : "smooth" });
}
file.addEventListener("change", () => take(file.files));
for (const t of ["dragover", "dragleave", "drop"]) drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.toggle("over", t === "dragover"); if (t === "drop") take(e.dataTransfer.files); });
drop.tabIndex = 0; drop.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); file.click(); } });
$(".check").addEventListener("click", check);
$(".try").addEventListener("click", () => {
  const A = `0x${"a1".repeat(20)}`, B = `0x${"b2".repeat(20)}`, C = `0x${"c3".repeat(20)}`, X = `0x${"e0".repeat(20)}`, t = (time, src, dst, amount, method) => ({ time, src, dst, amount, method, plain: method === "transfer" }), P = (n) => `0x${String(n).repeat(40)}`;
  txs = [t(1000, X, A, 1, "transfer"), t(1300, X, B, 1.05, "transfer"), t(90000, X, C, 0.4, "transfer"), t(200000, X, C, 0.9, "transfer"), t(210000, P(7), C, 0.000001, "transfer"), t(5000, A, P(1), 0, "swap"), t(5030, B, P(1), 0, "swap"), t(6000, A, P(2), 0, "stake"), t(6500, B, P(2), 0, "stake"), t(400000, C, P(3), 0, "mint")];
  own.value = [A, B, C].join("\n"); check();
});
$(".copy").addEventListener("click", async (e) => { try { await navigator.clipboard.writeText($(".letter").value); e.target.textContent = "Copied"; } catch { $(".letter").select(); e.target.textContent = "Press Ctrl+C to copy"; } setTimeout(() => { e.target.textContent = "Copy the message"; }, 2500); });
