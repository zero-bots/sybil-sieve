// The demo claimant page: the real widget, with an invented wallet and an invented desk that lives in this page.
import { $, el } from "./lib/kit.js";
const at = (n) => `0x${n.repeat(20)}`, PEOPLE = { "A family member": [at("a1"), "suspect", "FUNDING_TREE"], "Someone in the grey area": [at("b7"), "review", "SAME_SCRIPT"], "An ordinary user": [at("c3"), "fine", "HUMAN_DIVERSE"], "Not on the list": [at("d9")] };
const box = $("wallet-check"), chips = $(".chips"); let me, used = 0;
await import("./widget.js");
const answer = (wallet, appealed = false) => { const [, verdict = null, clue = null] = wallet === me[0] ? me : []; return { wallet, listed: !!verdict, verdict, clue, appealed }; };
box.ask = async (path, body) => path.startsWith("/v1/message") ? { message: "demo" } : answer(me[0], path === "/v1/appeal" || undefined);
box.provider = { request: async ({ method }) => method === "eth_requestAccounts" ? [used++ ? at(`e${used % 10}`) : me[0]] : "0x" };
for (const [name, who] of Object.entries(PEOPLE)) chips.append(el("button", { className: "btn line", type: "button", textContent: name, onclick: (e) => { me = who; used = 0; box.also = []; [...chips.children].forEach((c) => c.setAttribute("aria-pressed", c === e.currentTarget)); box.start(); } }));
chips.firstChild.click();
