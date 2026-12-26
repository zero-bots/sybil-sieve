// Claim-page widget. Lets a wallet owner see their own result and answer it. Talks only to the desk you run (python -m sybil_sieve.appeals).
//   <script src="widget.js" defer></script>
//   <wallet-check desk="https://desk.example.org"></wallet-check>
(() => {
  const CSS = `:host{display:block;max-width:30rem;font:400 1rem/1.5 system-ui,sans-serif;color:#0B0D10}
.box{border:2px solid #0B0D10;border-radius:18px;padding:22px;background:#fff;display:grid;gap:14px}h3{font-size:1.35rem;line-height:1.2;margin:0}p{margin:0}
button{font:inherit;font-weight:600;min-height:48px;padding:10px 20px;border:0;border-radius:12px;background:#0B0D10;color:#fff;cursor:pointer}button.line{background:none;color:inherit;border:2px solid #0B0D10}
button:disabled{opacity:.5;cursor:wait}:focus-visible{outline:3px solid #5B8C00;outline-offset:3px}textarea{font:inherit;width:100%;box-sizing:border-box;border:2px solid #0B0D10;border-radius:12px;padding:12px}
label{display:grid;gap:6px}.err{color:#B3261E}.err:empty{display:none}.mono{font-family:ui-monospace,monospace;overflow-wrap:anywhere}.row{display:flex;gap:10px;flex-wrap:wrap}`;
  const CLUE = { FUNDING_TREE: "Several wallets on the list were first paid from the same place, in similar amounts.", SAME_SCRIPT: "Several wallets did nearly the same steps.", SAME_SLOT: "Several wallets started at the same moment.", HUMAN_DIVERSE: "No single clue stands out." };
  const TITLE = { suspect: "Your wallet is marked for review", review: "Your wallet needs a closer look", fine: "Nothing stands out about your wallet" };
  const make = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };

  customElements.define("wallet-check", class extends HTMLElement {
    connectedCallback() {
      if (this.shadowRoot) return;
      const sheet = new CSSStyleSheet(); sheet.replaceSync(CSS);
      this.attachShadow({ mode: "open" }).adoptedStyleSheets = [sheet];
      this.box = make("div", { className: "box" }); this.shadowRoot.append(this.box); this.also = []; this.start();
    }
    wallet() { return this.provider ?? window.ethereum; }   // set .provider to use your own wallet connection
    show(...kids) { this.err = make("p", { className: "err" }); this.err.setAttribute("role", "alert"); this.box.replaceChildren(...kids, this.err); }
    async ask(path, body) {
      const r = await fetch(this.getAttribute("desk").replace(/\/$/, "") + path, body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      const got = await r.json(); if (!r.ok) throw new Error(got.error); return got;
    }
    async sign() {
      const w = this.wallet(); if (!w) throw new Error("No wallet found in this browser. Open this page in your wallet’s browser.");
      const [account] = await w.request({ method: "eth_requestAccounts" }), { message } = await this.ask(`/v1/message?wallet=${account}`);
      const hex = `0x${[...new TextEncoder().encode(message)].map((b) => b.toString(16).padStart(2, "0")).join("")}`;
      return { message, signature: await w.request({ method: "personal_sign", params: [hex, account] }), account: account.toLowerCase() };
    }
    async run(button, work) {
      button.disabled = true; this.err.textContent = "";
      try { await work(); } catch (e) { this.err.textContent = e.code === 4001 ? "You closed the request. Nothing was sent." : e instanceof TypeError ? "The desk can’t be reached. Try again in a few minutes." : e.message; } finally { button.disabled = false; }
    }
    start() {
      const b = make("button", { type: "button", textContent: "Check my wallet" });
      b.addEventListener("click", () => this.run(b, async () => { this.proof = await this.sign(); this.result(await this.ask("/v1/mine", this.proof)); }));
      this.show(make("h3", { textContent: "See the result of your wallet" }), make("p", { textContent: "You sign a short text to show the wallet is yours. It moves nothing and costs nothing. Nobody asks for your seed phrase." }), b);
    }
    result(r) {
      const id = make("p", { className: "mono", textContent: r.wallet });
      if (!r.listed) return this.show(make("h3", { textContent: "This wallet is not on the list" }), id);
      const kids = [make("h3", { textContent: TITLE[r.verdict] ?? r.verdict }), id];
      if (r.verdict !== "fine") kids.push(make("p", { textContent: `${CLUE[r.clue] ?? ""} This is a reason to look closer, not proof about you.` }));
      if (r.appealed) kids.push(make("p", { textContent: "We have your answer. A person will read it." }));
      else if (r.verdict !== "fine") kids.push(this.form());
      this.show(...kids);
    }
    form() {
      const text = make("textarea", { rows: 4, maxLength: 2000 }), more = make("button", { type: "button", className: "line", textContent: "Add another wallet of mine" }), send = make("button", { type: "button", textContent: "Send my answer" }), list = make("p", { className: "mono" });
      more.addEventListener("click", () => this.run(more, async () => {
        const p = await this.sign();
        if (p.account === this.proof.account || this.also.some((x) => x.account === p.account)) throw new Error("Switch to your other wallet first, then press this again.");
        this.also.push(p); list.textContent = this.also.map((x) => x.account).join(" ");
      }));
      send.addEventListener("click", () => this.run(send, async () => {
        if (!text.value.trim()) throw new Error("Write a sentence or two first.");
        const bare = ({ message, signature }) => ({ message, signature });
        this.result(await this.ask("/v1/appeal", { ...bare(this.proof), text: text.value, also: this.also.map(bare) }));
      }));
      return make("div", { className: "box" }, make("label", {}, "What should the team know?", text), list, make("div", { className: "row" }, send, more));
    }
  });
})();
