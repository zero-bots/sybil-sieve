import { $, $$, calm, clamp, mix, ease, load, stage, dot, ring, sieve, pack, random, reveal, el, LIME, INK, CORAL, LIGHT, FOG, STEEL, LILAC, DEEP } from "./lib/kit.js";
import { open, groups, place } from "./lib/puzzle.js";

const pct = (x) => `${Math.round(x * 100)}%`;
const oops = (e) => console.error("Could not load the data for this section:", e);

/* Hero: single wallets fall through the mesh and pile up below. Linked clumps stay on it until they are swept away. */
{
  const box = $(".hero"), rnd = random(4), tally = $$(".tally b", box), G = 7.4;
  let top = 0, S = { x: 0, y: 0, rx: 1, ry: 1 }, singles = [], clumps = [], due = 0, tilt = 0, want = 0, scale = 1, hill = 0, base = 0, slots = [], used = 0, sink = 0, people = 0, farms = 0;
  const ground = (x) => base - hill * Math.exp(-(((x - S.x) / (S.rx * 0.95)) ** 2));
  const fresh = (y) => ({ x: (rnd() - 0.5) * 0.94, y, v: 40, r: 5 + rnd() * 5, spot: null, rest: false });
  const layout = (w, h) => {
    const wide = w > 900;
    S = wide ? { x: Math.min(w * 0.755, w / 2 + 380), y: h * 0.47, rx: Math.min(w * 0.215, 360) } : { x: w / 2, y: h - 218, rx: Math.min(w * 0.4, 250) };
    top = wide ? -20 : h - 400;   // on phones the wallets start below the text
    S.ry = S.rx * 0.27; scale = clamp(S.rx / 340, 0.55, 1.1); hill = wide ? 74 : 34; base = h - (wide ? 84 : 78);
    const r = G * scale, W = S.rx * 0.82, high = wide ? Math.min(h * 0.17, 150) : 66;
    slots = [];
    for (let row = 0; row * r * 1.74 < high; row++) for (let x = -W + (row % 2) * r; x < W; x += r * 2.02) {
      if (row * r * 1.74 < high * (1 - (Math.abs(x) / W) ** 1.5)) slots.push({ x: S.x + x, y: ground(S.x + x) - r * 0.8 - row * r * 1.74, key: row + rnd() * 1.6 });
    }
    slots.sort((a, b) => a.key - b.key);
    singles = slots.slice(0, Math.floor(slots.length * 0.25)).map((s) => ({ ...fresh(s.y), x: s.x, spot: s, rest: true }));
    used = people = singles.length; farms = 0; sink = 0;
    singles.push(...Array.from({ length: wide ? 26 : 16 }, () => fresh(top + rnd() * (S.y - top))));
    clumps = []; due = 0;
  };
  const drop = () => {
    const n = 7 + Math.floor(rnd() * 13), lane = [-0.5, 0.42, -0.04][clumps.length % 3];
    clumps.push({ n, x: lane * S.rx + (rnd() - 0.5) * 30, y: top - 100, v: 0, age: 0, spin: rnd() * 6, r: (10 + rnd() * 3) * scale, out: 0, hit: false });
  };
  const view = stage($("canvas", box), (ctx, w, h, dt, time) => {
    tilt = mix(tilt, want + Math.sin(time * 0.8) * 0.018, Math.min(1, dt * 4));
    due -= dt;
    if (due <= 0 && clumps.filter((c) => !c.out).length < 3) { drop(); due = 1.5; }
    const meshY = (x) => S.y + Math.tan(tilt) * x;
    ctx.fillStyle = LILAC; ctx.beginPath(); ctx.moveTo(0, h);
    for (let x = 0; x <= w + 12; x += 12) ctx.lineTo(x, ground(x));
    ctx.lineTo(w + 12, h); ctx.fill();
    sieve(ctx, S.x, S.y, S.rx, S.ry, INK, false, tilt);
    ctx.lineCap = "round";
    if (used >= slots.length && !sink && !singles.some((p) => p.spot && !p.rest)) sink = 0.001;   // a full pile sinks away and a new one starts
    if (sink) { sink += dt; if (sink > 1.6) { singles = singles.filter((p) => !p.rest); used = 0; sink = 0; } }
    const landed = [];
    for (const p of singles) {
      let x = p.x, y = p.y, r = G * clamp(1.6 - sink);
      if (!p.rest) {
        const px = p.x * S.rx, gap = meshY(px) - p.y;
        if (!p.spot && gap < 0 && used < slots.length && !sink) Object.assign(p, { spot: slots[used++], y0: p.y });
        p.v = Math.min(300, p.v + 260 * dt); p.y += p.v * (Math.abs(gap) < 26 ? 0.35 : 1) * dt;
        const t = p.spot ? ease(clamp((p.y - p.y0) / (p.spot.y - p.y0))) : 0;
        x = p.spot ? mix(S.x + px, p.spot.x, t) : S.x + px; y = p.y; r = mix(p.r, G, t);
        if (p.spot && p.y >= p.spot.y) { Object.assign(p, { rest: true, x: p.spot.x, y: p.spot.y }); y = p.y; people++; landed.push(fresh(top - rnd() * 60)); }
        else if (!p.spot && p.y > ground(x)) Object.assign(p, fresh(top - rnd() * 60));
      }
      dot(ctx, x, y + (p.rest ? sink * 40 : 0), r * scale * clamp((y - top) / 40), INK);
    }
    singles.push(...landed);
    for (const c of clumps) {
      c.age += dt;
      const R = c.r * 1.45 * Math.sqrt(c.n), floor = meshY(c.x) - R * 0.72 + S.ry * 0.25;
      if (c.age > 7.5 && !c.out) c.out = 0.001;
      if (c.out) { c.out += dt; c.x += (c.x < 0 ? -1 : 1) * 620 * c.out * dt; c.y -= 260 * (0.5 - c.out) * dt; }
      else {
        c.v += 900 * dt; c.y += c.v * dt;
        if (c.y > floor) { if (!c.hit) { c.hit = true; farms++; } c.y = floor; c.v = c.v > 60 ? -c.v * 0.34 : 0; }
      }
      const near = clamp((c.y - top + 70) / 60);
      const squash = c.out ? 1 : clamp(1 - (c.y - floor + 14) / 90, 0.8, 1), nodes = [];
      for (let i = 0; i < c.n; i++) { const [a, b] = pack(i, c.r * 2.5), t = c.spin + tilt * 3 + c.out * 2; nodes.push([S.x + c.x + (a * Math.cos(t) - b * Math.sin(t)) / squash, c.y + (a * Math.sin(t) + b * Math.cos(t)) * squash]); }
      ctx.strokeStyle = "#A31D25"; ctx.lineWidth = 2.5 * scale; ctx.beginPath();
      if (near > 0.5) nodes.forEach(([x, y]) => { ctx.moveTo(...nodes[0]); ctx.lineTo(x, y); }); ctx.stroke();
      nodes.forEach(([x, y]) => dot(ctx, x, y, c.r * near, CORAL));
    }
    clumps = clumps.filter((c) => c.out < 2.4);
    sieve(ctx, S.x, S.y, S.rx, S.ry, INK, true, tilt);
    [people, farms].forEach((n, i) => { if (tally[i].textContent !== `${n}`) tally[i].textContent = n; });
  }, { resize: layout, settle: 110 });
  box.addEventListener("pointermove", (e) => { want = clamp((e.clientX - S.x) / S.rx, -1, 1) * 0.1; });
  box.addEventListener("pointerleave", () => { want = 0; });
  const b = $(".pause", box);
  if (calm) b.hidden = true;
  let off = false;
  b.addEventListener("click", () => { off = !off; view.pause(off); b.textContent = off ? "▶" : "II"; b.setAttribute("aria-label", off ? "Play the animation" : "Pause the animation"); });
}

/* Incident: 14,000 dots, one per wallet, pulled into one clump as you scroll. */
{
  const box = $(".incident"), N = 14000, rnd = random(2), num = $(".count", box);
  const from = new Float32Array(N * 2), to = new Float32Array(N * 2), at = new Float32Array(N);
  let shown = 0, goal = 0;
  const view = stage($("canvas", box), (ctx, w, h, dt) => {
    shown = calm ? 1 : mix(shown, goal, Math.min(1, dt * 7));
    const s = w < 700 ? 1.6 : 2.2;
    for (const caught of [false, true]) {
      ctx.fillStyle = caught ? CORAL : "#5B6576";
      for (let i = 0; i < N; i++) {
        const t = clamp((shown * 1.5 - at[i]) / 0.42);
        if (t > 0 !== caught) continue;
        const k = ease(t);
        ctx.fillRect(mix(from[2 * i], to[2 * i], k), mix(from[2 * i + 1], to[2 * i + 1], k), caught ? s : s * 0.8, caught ? s : s * 0.8);
      }
    }
    num.textContent = Math.round(N * clamp(shown * 1.04)).toLocaleString("en-US");
  }, {
    resize: (w, h) => {
      const R = Math.min(w * (w < 700 ? 0.42 : 0.26), h * (w < 700 ? 0.25 : 0.235)), cx = w < 700 ? w / 2 : w * 0.72, cy = 84 + R;
      for (let i = 0; i < N; i++) {
        const a = i * 2.39996, r = R * Math.sqrt(i / N);
        from[2 * i] = rnd() * w; from[2 * i + 1] = rnd() * h; to[2 * i] = cx + Math.cos(a) * r; to[2 * i + 1] = cy + Math.sin(a) * r;
        at[i] = clamp(Math.hypot(from[2 * i] - cx, from[2 * i + 1] - cy) / Math.hypot(w, h) + rnd() * 0.25);
      }
    },
  });
  const read = () => { const r = box.getBoundingClientRect(); goal = clamp(-r.top / (r.height - innerHeight) * 1.15); };
  addEventListener("scroll", read, { passive: true }); read();
  if (calm) { box.style.height = "auto"; view.redraw(); }
}

/* Lenses: the same 160 wallets regroup by whichever clue the text is talking about. */
load("field.json").then((data) => {
  const ws = open(data), spots = ws.map(() => ({ x: 0, y: 0, vx: 0, vy: 0, tx: 0, ty: 0, hub: null }));
  let lens = "none", W = 0, H = 0, fresh = true, since = 0;
  const caught = ws.filter((w) => w.bot && w.p >= 0.5).length, wrong = ws.filter((w) => !w.bot && w.p >= 0.5).length, bots = ws.filter((w) => w.bot).length;
  $(".lens-result").textContent = `In this round it flags ${caught} of ${bots} farm wallets, and ${wrong} of ${ws.length - bots} real people by mistake.`;
  const R = () => clamp(Math.min(W, H) / 74, 4.2, 8.5);
  const arrange = () => {
    if (!W) return;
    const rnd = random(31), r = R(), gap = r * 2.7;
    if (lens === "slot" || lens === "score") {
      const last = Math.max(...ws.map((w) => w.firstSlot ?? 0)), col = new Map(), step = r * 2.2;
      for (const w of [...ws].sort((a, b) => (a.firstSlot ?? 0) - (b.firstSlot ?? 0))) {
        const x = lens === "slot" ? (w.firstSlot ?? 0) / last : w.p, k = Math.round(x * (W - 60) / step), n = col.get(k) ?? 0;
        col.set(k, n + 1);
        const rows = Math.floor((H * 0.8) / step), lane = Math.floor(n / rows);
        Object.assign(spots[w.i], { tx: 30 + k * step + lane * step * 0.5, ty: H * 0.88 - (n % rows) * step, hub: null });
      }
    } else {
      const gs = lens === "none" ? ws.map((w) => [w]) : groups(ws, lens);
      for (const [i, [x, y, hx, hy]] of place(gs, W, H, gap, rnd, 14)) Object.assign(spots[i], { tx: x, ty: y, hub: hx === null ? null : [hx, hy] });
    }
    if (fresh || calm) for (const s of spots) { s.x = s.tx; s.y = s.ty; }
    fresh = false; since = 0;
  };
  const view = stage($(".lens-view canvas"), (ctx, w, h, dt, time) => {
    since += dt;
    const r = R(), show = lens === "score", link = calm ? 1 : clamp(since * 1.4 - 0.5);
    for (const [i, s] of spots.entries()) {
      s.vx += ((s.tx - s.x) * 38 - s.vx * 9) * dt; s.vy += ((s.ty - s.y) * 38 - s.vy * 9) * dt;
      s.x += s.vx * dt; s.y += s.vy * dt;
      if (lens === "none") { s.x += Math.sin(time * 0.7 + i) * 0.12; s.y += Math.cos(time * 0.6 + i * 2) * 0.12; }
    }
    if (link) { ctx.strokeStyle = "#3A3160"; ctx.globalAlpha = link * 0.55; ctx.lineWidth = 1.2; ctx.beginPath(); for (const s of spots) if (s.hub) { ctx.moveTo(...s.hub); ctx.lineTo(s.x, s.y); } ctx.stroke(); ctx.globalAlpha = 1; }
    if (lens === "slot" || show) {
      ctx.strokeStyle = ctx.fillStyle = "#3A3160"; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(24, h * 0.88 + r * 2); ctx.lineTo(w - 24, h * 0.88 + r * 2); ctx.stroke();
      ctx.font = "500 15px 'Space Grotesk'"; ctx.textAlign = "left"; ctx.fillText(show ? "Person" : "Earlier", 24, h * 0.88 + r * 2 + 24); ctx.textAlign = "right"; ctx.fillText(show ? "Farm" : "Later", w - 24, h * 0.88 + r * 2 + 24);
    }
    for (const [i, s] of spots.entries()) {
      const k = ws[i];
      dot(ctx, s.x, s.y, r, show && k.bot ? DEEP : INK);
      if (show && k.kind === 1) dot(ctx, s.x, s.y, r * 0.5, LILAC);
    }
  }, { resize: (w, h) => { W = w; H = h; fresh = true; arrange(); } });
  const io = new IntersectionObserver((es) => { for (const e of es) if (e.isIntersecting && lens !== e.target.dataset.lens) { lens = e.target.dataset.lens; arrange(); view.redraw(); } }, { rootMargin: innerWidth > 900 ? "-45% 0px -45% 0px" : "-68% 0px -22% 0px" });
  $$(".lens-steps section").forEach((s) => io.observe(s));
}).catch(oops);

/* Clone slider: only the clone counts that were actually simulated. */
load("clones.json").then(({ clones, curve, runs }) => {
  const input = $("#clones"), out = $("output[for=clones]"), S = { record: curve["specialist|record"], contribution: curve["specialist|contribution"] };
  let k = 0, eased = 0;
  input.max = clones.length - 1;
  const views = $$(".payout").map((box) => {
    const v = S[box.dataset.curve], old = box.dataset.curve === "record";
    return stage($("canvas", box), (ctx, w, h, dt) => {
      const X = (i) => 16 + i / (clones.length - 1) * (w - 32), Y = (y) => h - 12 - y * (h - 24);
      eased = calm ? k : mix(eased, k, Math.min(1, dt * 5));
      ctx.lineWidth = 2; ctx.strokeStyle = "#0B0D1026"; ctx.beginPath(); ctx.moveTo(0, Y(v[0])); ctx.lineTo(w, Y(v[0])); ctx.stroke();
      ctx.lineWidth = 7; ctx.lineJoin = ctx.lineCap = "round"; ctx.strokeStyle = old ? CORAL : INK; ctx.beginPath();
      v.forEach((y, i) => ctx.lineTo(X(i), Y(y))); ctx.stroke();
      const i = Math.floor(eased), y = mix(v[i], v[Math.min(i + 1, v.length - 1)], eased - i);
      dot(ctx, X(eased), Y(y), 13, INK); dot(ctx, X(eased), Y(y), 7, old ? CORAL : LIME);
    });
  });
  const keys = stage($(".hotkeys"), (ctx, w, h, dt) => {
    const n = clones[k] + 1, r = Math.min(15, w / 46), step = r * 2.2;
    for (let i = 0; i < 20; i++) { const x = r + 2 + i * step, y = h / 2; i < n ? dot(ctx, x, y, r, i ? CORAL : INK) : ring(ctx, x, y, r - 1, "#0B0D1033"); }
  });
  const set = () => {
    k = +input.value; out.textContent = clones[k]; input.setAttribute("aria-valuetext", `${clones[k]} clones`);
    for (const box of $$(".payout")) $("b", box).textContent = `${(S[box.dataset.curve][k] * 100).toFixed(1)}%`;
    [...views, keys].forEach((v) => v.redraw());
  };
  $(".clones-note").textContent = `Share of all miner pay that goes to this operator, against two other honest miners. Average of ${runs} simulated runs. Clones add small random noise to hide.`;
  input.addEventListener("input", set); set();
}).catch(oops);

/* One round: a small looping scene, one part per step. */
{
  const box = $(".round"), items = $$(".steps button", box), rnd = random(12);
  let step = 0, clock = 0;
  const batch = Array.from({ length: 24 }, (_, i) => ({ bot: i % 3 === 0, x: rnd(), y: rnd(), shuffle: [0, 1, 2, 3].map(() => rnd()) })), adds = [0.62, 0.38, 0, 0], names = ["Miner A", "Miner B", "Clone", "Clone"];
  const view = stage($("canvas", box), (ctx, w, h, dt) => {
    clock += dt;
    const t = calm ? 1 : clamp(clock / 2.4), k = ease(t), u = Math.min(w / 640, h / 520), V = [w * 0.17, h * 0.5], M = [0, 1, 2, 3].map((i) => [w * 0.78, h * (0.14 + 0.24 * i)]);
    const label = (s, x, y, c = FOG, a = "center") => { ctx.fillStyle = c; ctx.font = `500 ${Math.max(13, 16 * u)}px 'Space Grotesk'`; ctx.textAlign = a; ctx.fillText(s, x, y); };
    const vr = 74 * u, mr = 42 * u;
    ctx.lineWidth = 2; ctx.strokeStyle = STEEL; ctx.beginPath(); M.forEach((m) => { ctx.moveTo(V[0] + vr, V[1]); ctx.bezierCurveTo(w * 0.45, V[1], w * 0.5, m[1], m[0] - mr, m[1]); }); ctx.stroke();
    ring(ctx, ...V, vr, LIGHT, 5 * u); label("Validator", V[0], V[1] + vr + 28 * u, LIGHT);
    M.forEach((m, i) => { ring(ctx, ...m, mr, LIGHT, 4 * u); label(names[i], m[0], m[1] + mr + 22 * u); });
    const inside = (c, r, d, size, color) => dot(ctx, c[0] + (d[0] - 0.5) * r * 1.25, c[1] + (d[1] - 0.5) * r * 1.25, size, color);
    const along = (m, q) => { const a = 1 - q, p0 = [V[0] + vr, V[1]], p1 = [w * 0.45, V[1]], p2 = [w * 0.5, m[1]], p3 = [m[0] - mr, m[1]]; return [0, 1].map((c) => a ** 3 * p0[c] + 3 * a * a * q * p1[c] + 3 * a * q * q * p2[c] + q ** 3 * p3[c]); };
    if (step === 0) { // hash chain sealing
      for (let i = 0; i < 6; i++) { const x = V[0] + vr + 30 * u + i * 42 * u, on = k * 6 > i; ring(ctx, x, V[1], 15 * u, on ? LIME : STEEL, 5 * u); }
      ctx.fillStyle = LIME; const s = 24 * u; ctx.fillRect(V[0] - s, V[1] - s * 0.3, 2 * s, 1.5 * s); ctx.strokeStyle = LIME; ctx.lineWidth = 7 * u; ctx.beginPath(); ctx.arc(V[0], V[1] - s * 0.3 - (1 - k) * 12 * u, s * 0.62, Math.PI, 0); ctx.stroke();
    } else batch.forEach((b) => { const a = step === 1 ? clamp(k * 1.6 - b.x * 0.6) : 1; inside([V[0], V[1] - (1 - a) * 160 * u], vr, [b.x, b.y], 6.5 * u * a, b.bot && step === 1 ? CORAL : LIGHT); });
    if (step === 2) M.forEach((m, i) => batch.forEach((b, j) => { const q = clamp(k * 1.7 - j / 24 * 0.7); if (q <= 0) return; if (q < 1) dot(ctx, ...along(m, q), 5 * u, LIGHT); else inside(m, mr, [b.shuffle[i], b.shuffle[(i + 1) % 4]], 4 * u, LIGHT); }));
    if (step === 3) M.forEach((m, i) => batch.forEach((b, j) => { const q = clamp(k * 1.7 - j / 24 * 0.7), c = (i < 2 || j % 2) && b.bot ? CORAL : LIGHT; if (q < 1) { inside(m, mr, [b.shuffle[i], b.shuffle[(i + 1) % 4]], 4 * u, c); if (q > 0) dot(ctx, ...along(m, 1 - q), 5 * u, c); } }));
    if (step >= 4) M.forEach((m, i) => {
      const a = adds[i] * (step === 4 ? k : 1);
      ctx.strokeStyle = LIME; ctx.lineWidth = 11 * u; ctx.lineCap = "butt"; ctx.beginPath(); ctx.arc(...m, mr - 8 * u, -Math.PI / 2, -Math.PI / 2 + a * 2 * Math.PI); ctx.stroke(); ctx.lineCap = "round";
      label(pct(a), m[0], m[1] + 6 * u, adds[i] ? LIME : CORAL);
    });
    if (step === 5) for (let i = 0; i < 5; i++) { // published pages with ticks
      const a = clamp(k * 5 - i); if (!a) continue;
      const x = V[0] + vr + (44 + i * 62) * u, y = V[1] - 32 * u, s = 48 * u;
      ctx.fillStyle = LIGHT; ctx.globalAlpha = a; ctx.fillRect(x, y, s, s * 1.3); ctx.strokeStyle = INK; ctx.lineWidth = 6 * u; ctx.beginPath(); ctx.moveTo(x + s * 0.25, y + s * 0.66); ctx.lineTo(x + s * 0.44, y + s * 0.86); ctx.lineTo(x + s * 0.76, y + s * 0.42); ctx.stroke(); ctx.globalAlpha = 1;
    }
    if (clock > 5.2 && !calm && !held) go((step + 1) % 6);
  });
  let held = false;
  const go = (i) => { step = i; clock = 0; items.forEach((b, j) => (j === i ? b.setAttribute("aria-current", "step") : b.removeAttribute("aria-current"))); view.redraw(); };
  items.forEach((b, i) => b.addEventListener("click", () => { held = true; go(i); }));
  go(0);
}

/* Real wallets: a hundred dots each, filled to the measured share. */
load("hop.json").then(({ auc }) => {
  for (const box of $$(".dots")) {
    const n = Math.round(auc.graph[`flagged_${box.dataset.flag}`] * 100), rnd = random(n), order = [...Array(100).keys()].sort(() => rnd() - 0.5);
    const cells = Array.from({ length: 100 }, (_, i) => { const e = el("i"); e.style.setProperty("--n", i); return e; });
    box.append(...cells);
    reveal(box, () => { box.parentElement.classList.add("seen"); order.slice(0, n).forEach((c, i) => setTimeout(() => cells[c].classList.add("on"), calm ? 0 : 900 + i * 22)); });
  }
}).catch(oops);

/* Replay of the published forty rounds. */
load("rounds.json").then(({ miners, rounds }) => {
  const NAMES = { graph: "Graph", baseline: "Baseline", copy_1: "Copy 1", copy_2: "Copy 2", noisy: "Noisy", slot_only: "Slot only", random: "Random", constant: "Constant", always_bot: "Always bot", inverted: "Inverted", slowpoke: "Too slow" };
  const box = $(".race"), input = $(".controls input"), out = $(".controls output"), play = $(".play");
  const rows = miners.map((m) => { const fill = el("div", { className: "fill" }), num = el("span", { className: "num" }); const row = el("div", {}, el("span", { textContent: NAMES[m] ?? m }), el("span", { className: "track" }, fill), num); box.append(row); return { row, fill, num }; });
  let timer = 0;
  const show = (r) => {
    input.value = r; out.textContent = `Round ${r + 1}`;
    rows.forEach(({ row, fill, num }, i) => {
      const s = rounds.slice(Math.max(0, r - 4), r + 1).reduce((a, x) => a + x.skill[i], 0) / Math.min(5, r + 1), pay = rounds[r].weights[i];
      fill.style.transform = `translateX(${(s - 1) * 100}%)`; row.classList.toggle("paid", pay > 0.005); num.textContent = pay > 0.005 ? pct(pay) : "0";
    });
  };
  const stop = () => { clearInterval(timer); timer = 0; play.textContent = "Play"; };
  const start = () => { let r = +input.value >= rounds.length - 1 ? 0 : +input.value; play.textContent = "Pause"; timer = setInterval(() => { show(r++); if (r >= rounds.length) stop(); }, 220); };
  input.max = rounds.length - 1;
  input.addEventListener("input", () => { stop(); show(+input.value); });
  play.addEventListener("click", () => (timer ? stop() : start()));
  show(rounds.length - 1);
  if (!calm) reveal(box, start);
}).catch(oops);

/* Small live pictures beside the three tools. */
{
  const art = {
    play(ctx, w, h, dt, t) {
      const rnd = random(6), swing = (Math.sin(t * 0.9) + 1) / 2, k = ease(clamp(swing * 1.6 - 0.3));
      [[0.24, 0.5, 13], [0.55, 0.36, 9], [0.8, 0.62, 16]].forEach(([x, y, n]) => { for (let i = 0; i < n; i++) { const [a, b] = pack(i, 20), fx = rnd() * w, fy = rnd() * h; dot(ctx, mix(fx, x * w + a, k), mix(fy, y * h + b, k), 7.5, k > 0.9 ? CORAL : LIGHT); } });
      for (let i = 0; i < 22; i++) dot(ctx, rnd() * w, rnd() * h, 5, "#4A5464");
    },
    scan(ctx, w, h, dt, t) {
      const rnd = random(8), x = ((t * 0.28) % 1.3 - 0.1) * w, rows = 7;
      for (let r = 0; r < rows; r++) for (let c = 0; c < 26; c++) { const px = (c + 0.7) * w / 26.4, py = (r + 0.8) * h / (rows + 0.6), bot = rnd() > 0.72; dot(ctx, px, py, 5.5, px < x ? (bot ? CORAL : LIME) : "#4A5464"); }
      ctx.fillStyle = LIGHT; ctx.fillRect(x, 0, 4, h);
    },
    verify(ctx, w, h, dt, t) {
      const n = 10, r = Math.min(w / 28, 22), on = (t * 5) % 16;
      for (let i = 0; i < n * 3; i++) { const x = w / 2 + (i % n - (n - 1) / 2) * r * 2.4, y = h / 2 + (Math.floor(i / n) - 1) * r * 2.9, ok = on * 2 > i; ring(ctx, x, y, r, ok ? LIME : "#4A5464", 4); if (ok) { ctx.strokeStyle = LIME; ctx.lineWidth = 4; ctx.beginPath(); ctx.moveTo(x - r * 0.4, y); ctx.lineTo(x - r * 0.08, y + r * 0.34); ctx.lineTo(x + r * 0.42, y - r * 0.34); ctx.stroke(); } }
    },
  };
  for (const c of $$("[data-art]")) stage(c, art[c.dataset.art], { settle: 45 });
}
