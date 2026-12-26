import { $, calm, load, el } from "./lib/kit.js";
import { Replay, checkChain, sha256 } from "./lib/score.js";

const go = $(".replay"), cheat = $(".cheat"), err = $(".err"), chain = $("[data-chain]"), weights = $("[data-weights]"), body = $(".sums tbody");
const circles = (box) => { box.replaceChildren(...Array.from({ length: 40 }, () => el("i"))); return [...box.children]; };
circles(chain); circles(weights);
let cache = null, busy = false;
const pause = () => new Promise((r) => setTimeout(r, calm ? 0 : 55));

async function run(tamper) {
  if (busy) return;
  busy = true; err.textContent = ""; $(".after").hidden = true; go.disabled = cheat.disabled = true;
  try {
    cache ??= await Promise.all([load("book.json"), load("rounds.json")]);
    const [book, pub] = structuredClone(cache), A = circles(chain), B = circles(weights), at = 12;
    if (tamper) { const a = book.rounds[at].answers[0]; book.rounds[at].answers[0] = a.map((x) => 10000 - x); }
    let prev = book.anchor, bad = 0, worst = 0, first = -1, out;
    const core = new Replay(book.miners);
    for (const [r, rd] of book.rounds.entries()) {
      const ok = (await sha256(rd.link)) === prev; prev = rd.link; A[r].className = ok ? "ok" : "bad"; if (!ok) bad++;
      out = core.step(r, rd);
      const d = Math.max(...out.weights.map((w, i) => Math.abs(w - pub.rounds[r].weights[i]))), good = d < 5e-5;
      worst = Math.max(worst, d); B[r].className = good ? "ok" : "bad"; if (!good) { bad++; if (first < 0) first = r; }
      B[r].title = `Round ${r + 1}: largest difference ${d.toExponential(1)}`;
      body.replaceChildren(...book.miners.map((m, i) => el("tr", {}, el("th", { textContent: m }), el("td", { className: "n", textContent: out.skill[i].toFixed(3) }), el("td", { className: "n", textContent: pub.rounds[r].weights[i].toFixed(4) }), el("td", { className: "n", textContent: out.weights[i].toFixed(4) }))));
      await pause();
    }
    const intact = await checkChain(book.anchor, book.rounds.map((r) => r.link));
    $(".verdict").textContent = bad ? `Caught. The numbers stop matching in round ${first + 1}.` : "Everything matches.";
    $(".verdict-more").textContent = bad ? "We flipped the best miner’s answers in round 13 inside your browser. Its pay no longer agrees with what was published." : `40 rounds, ${40 * book.miners.length} weights, largest difference ${worst < 1e-5 ? "under 0.00001" : worst.toFixed(6)}. The question chain is ${intact ? "intact" : "broken"}.`;
    $(".after").hidden = false;
  } catch (e) { err.textContent = "The run did not load. Check your connection and try again."; console.error(e); }
  busy = false; go.disabled = cheat.disabled = false;
}
go.addEventListener("click", () => run(false));
cheat.addEventListener("click", () => run(true));
