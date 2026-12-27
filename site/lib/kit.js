// Shared by every page: canvas helpers, the animation loop, the menu, and the small sieve in the footer.
export const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
export const root = document.body.dataset.root ?? "";
export const $ = (s, el = document) => el.querySelector(s), $$ = (s, el = document) => [...el.querySelectorAll(s)];
export const load = async (name) => { const r = await fetch(`${root}data/${name}`); if (!r.ok) throw new Error(`${name}: ${r.status}`); return r.json(); };
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const mix = (a, b, t) => a + (b - a) * t;
export const ease = (t) => t * t * (3 - 2 * t);
export const LIME = "#C6FF3D", INK = "#0B0D10", CORAL = "#FF6B6B", LIGHT = "#F2F4F7", FOG = "#98A2B3", STEEL = "#252B36", LILAC = "#BFAEFF", DEEP = "#D92B38";
export const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids.filter((k) => k != null)); return e; };

/** Repeatable random numbers, so a drawing looks the same on every visit. */
export function random(seed) {
  return () => { seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}

/**
 * Runs draw(ctx, w, h, dt, time) while the canvas is on screen and the tab is visible.
 * With reduced motion it draws one settled frame, and again only when redraw() is called.
 */
export function stage(canvas, draw, { settle = 0, resize } = {}) {
  const ctx = canvas.getContext("2d");
  let w = 0, h = 0, seen = false, raf = 0, last = 0, time = 0, paused = false;
  const paint = (dt) => { if (!w) return; ctx.clearRect(0, 0, w, h); time += dt; draw(ctx, w, h, dt, time); };
  const tick = (now) => { raf = 0; paint(Math.min(0.04, (now - last) / 1000 || 0.016)); last = now; run(); };
  const run = () => { if (!raf && seen && !paused && !calm && !document.hidden) raf = requestAnimationFrame(tick); };
  const still = () => { if (!w) return; for (let i = 0; i < settle; i++) draw(ctx, w, h, 0.033, (time += 0.033)); paint(0); };
  new ResizeObserver(() => {
    const d = Math.min(2, devicePixelRatio || 1), nw = canvas.clientWidth, nh = canvas.clientHeight;
    if (!nw || (nw === w && nh === h)) return;
    w = nw; h = nh; canvas.width = w * d; canvas.height = h * d; ctx.setTransform(d, 0, 0, d, 0, 0);
    resize?.(w, h);
    calm ? still() : paint(0);
  }).observe(canvas);
  new IntersectionObserver(([e]) => { seen = e.isIntersecting; last = performance.now(); run(); }, { rootMargin: "80px" }).observe(canvas);
  document.addEventListener("visibilitychange", () => { last = performance.now(); run(); });
  return { redraw: () => (calm ? still() : paint(0)), pause: (p) => { paused = p; last = performance.now(); run(); } };
}

export function dot(ctx, x, y, r, fill) { ctx.fillStyle = fill; ctx.beginPath(); ctx.arc(x, y, Math.max(0, r), 0, 7); ctx.fill(); }
export function ring(ctx, x, y, r, stroke, width = 2) { ctx.strokeStyle = stroke; ctx.lineWidth = width; ctx.beginPath(); ctx.arc(x, y, r, 0, 7); ctx.stroke(); }

/** Sunflower packing: spot i of a round clump whose dots are gap apart. */
export const pack = (i, gap) => { const a = i * 2.39996, r = gap * 0.62 * Math.sqrt(i); return [Math.cos(a) * r, Math.sin(a) * r]; };

/** The rim and mesh of the logo's sieve, drawn in perspective. front=false draws the back half. */
export function sieve(ctx, cx, cy, rx, ry, color, front, tilt = 0) {
  ctx.save(); ctx.translate(cx, cy); ctx.rotate(tilt); ctx.strokeStyle = color; ctx.lineCap = "round";
  if (!front) {
    ctx.save(); ctx.beginPath(); ctx.ellipse(0, 0, rx, ry, 0, 0, 7); ctx.clip();
    ctx.lineWidth = Math.max(1, rx / 170); ctx.globalAlpha = 0.5; ctx.beginPath();
    for (let i = -14; i <= 14; i++) { const x = i * rx / 7; ctx.moveTo(x - rx, -ry); ctx.lineTo(x + rx, ry); ctx.moveTo(x + rx, -ry); ctx.lineTo(x - rx, ry); }
    ctx.stroke(); ctx.restore();
  }
  ctx.lineWidth = Math.max(3, rx / 24); ctx.beginPath(); ctx.ellipse(0, 0, rx, ry, 0, front ? 0 : Math.PI, front ? Math.PI : 2 * Math.PI); ctx.stroke();
  ctx.restore();
}

export const reveal = (node, fn, threshold = 0.35) => { const o = new IntersectionObserver(([e]) => { if (e.isIntersecting) { o.disconnect(); fn(); } }, { threshold }); o.observe(node); };

const menu = $(".menu"), nav = $("#nav");
menu.addEventListener("click", () => { const open = nav.classList.toggle("open"); menu.setAttribute("aria-expanded", open); menu.textContent = open ? "Close" : "Menu"; });
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && nav.classList.contains("open")) menu.click(); });
for (const a of $$(".nav a")) if (new URL(a.href).pathname === location.pathname || (a.href.endsWith("/docs/") && location.pathname.includes("/docs/"))) a.setAttribute("aria-current", "page");

{ // text size, remembered on this device
  const b = $(".size"), set = (on) => { document.documentElement.classList.toggle("big", on); b.setAttribute("aria-pressed", on); b.textContent = on ? "Normal text" : "Larger text"; };
  let on = false; try { on = localStorage.getItem("big") === "1"; } catch { /* storage is off */ }
  set(on); b.addEventListener("click", () => { on = !on; set(on); try { localStorage.setItem("big", on ? "1" : "0"); } catch { /* storage is off */ } });
}

{ // footer: people keep slipping through, the clumps stay
  const rnd = random(9), bits = Array.from({ length: 46 }, () => ({ x: rnd(), y: rnd(), v: 0.16 + rnd() * 0.14 }));
  stage($(".foot-sieve"), (ctx, w, h, dt) => {
    const cy = h * 0.56, rx = Math.min(w * 0.42, 420), ry = rx * 0.17, cx = w / 2;
    sieve(ctx, cx, cy, rx, ry, FOG, false);
    for (const b of bits) { b.y += b.v * dt; if (b.y > 1) { b.y = 0; b.x = rnd(); } dot(ctx, cx + (b.x - 0.5) * rx * 1.5, b.y * h, 4, LIME); }
    [-0.5, 0.05, 0.55].forEach((x, k) => { for (let i = 0; i < 7; i++) { const [a, b] = pack(i, 11); dot(ctx, cx + x * rx + a, cy - 8 + b * 0.8, 6, CORAL); } });
    sieve(ctx, cx, cy, rx, ry, LIGHT, true);
  });
}
if ("serviceWorker" in navigator && location.protocol === "https:") navigator.serviceWorker.register(`${root}sw.js`).catch(() => {});
