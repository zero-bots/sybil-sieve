import { $, $$, calm, root, el } from "./lib/kit.js";
if (calm) $$("svg").forEach((s) => s.pauseAnimations?.());
for (const pre of $$(".md pre")) {
  const b = el("button", { type: "button", textContent: "Copy" }), box = el("div", { className: "code" });
  pre.replaceWith(box); box.append(pre, b);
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
const links = new Map($$(".toc a").map((a) => [a.hash.slice(1), a]));
const io = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) links.forEach((a, id) => (id === e.target.id ? a.setAttribute("aria-current", "true") : a.removeAttribute("aria-current"))); }), { rootMargin: "-80px 0px -70% 0px" });
$$(".md h2").forEach((h) => io.observe(h));
