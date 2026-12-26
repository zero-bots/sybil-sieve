import { $, $$, calm, root, el } from "./lib/kit.js";
import { chute, scene } from "./lib/scenes.js";
const top = $(".scene"), show = scene($("canvas", top), top.dataset.scene), hold = $(".pause", top);
if (calm) hold.hidden = true; else hold.addEventListener("click", () => { const on = hold.getAttribute("aria-pressed") !== "true"; hold.setAttribute("aria-pressed", on); hold.textContent = on ? "Play" : "Pause"; show.pause(on); });
if (calm) $$("svg").forEach((s) => s.pauseAnimations?.());
for (const pre of $$(".md pre")) {
  const b = el("button", { type: "button", textContent: "Copy" }), box = el("div", { className: "code" });
  pre.replaceWith(box); box.append(el("div", { className: "code-top" }, el("span", { textContent: pre.dataset.name }), b), pre);
  b.addEventListener("click", async () => { try { await navigator.clipboard.writeText(pre.textContent.trimEnd()); b.textContent = "Copied"; } catch { b.textContent = "Select the text to copy it"; } setTimeout(() => { b.textContent = "Copy"; }, 1800); });
}
const box = $(".find"), hits = $(".hits"), side = $(".side-links");
$(".docs-menu")?.addEventListener("click", (e) => { const open = side.classList.toggle("open"); e.target.setAttribute("aria-expanded", open); });
let index = null;
box.addEventListener("input", async () => {
  const words = box.value.toLowerCase().split(/\s+/).filter(Boolean);
  index ??= await fetch(`${root}docs/search.json`).then((r) => r.json()).catch(() => []);
  const found = words.length ? index.filter((s) => words.every((w) => `${s.page} ${s.title} ${s.text}`.toLowerCase().includes(w))).sort((a, b) => words.every((w) => b.title.toLowerCase().includes(w)) - words.every((w) => a.title.toLowerCase().includes(w))).slice(0, 8) : [];
  hits.replaceChildren(...found.map((s) => el("a", { href: `${root}docs/${s.url}` }, s.title, el("span", { textContent: s.page }))), ...(words.length && !found.length ? [el("p", { className: "soft", textContent: "Nothing found. Try one shorter word." })] : []));
});
const rail = $(".toc"), links = $$(".toc a"), heads = links.map((a) => document.getElementById(decodeURIComponent(a.hash.slice(1))));
if (links.length) {
  const drop = chute($("canvas", rail), () => links.map((a) => a.offsetTop + a.offsetHeight - 6));
  let queued = false;
  const read = () => {
    queued = false; let k = 0; heads.forEach((h, i) => { if (h.getBoundingClientRect().top < innerHeight * 0.35) k = i; });
    if (scrollY + innerHeight > document.querySelector(".foot").offsetTop) k = links.length - 1;
    links.forEach((a, i) => (i === k ? a.setAttribute("aria-current", "true") : a.removeAttribute("aria-current"))); drop(k);
  };
  addEventListener("scroll", () => { if (!queued) { queued = true; requestAnimationFrame(read); } }, { passive: true }); read();
}
for (const v of $$(".md video")) if (!calm) new IntersectionObserver(([e]) => (e.isIntersecting ? v.play().catch(() => {}) : v.pause()), { threshold: 0.4 }).observe(v);
