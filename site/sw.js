// Network first, so a new version shows at once. The cache is only for when you are offline.
const CACHE = "sieve-6846599631", FILES = ["./", "404.html", "assets/logo.svg", "base.js", "docs/changes.html", "docs/glossary.html", "docs/index.html", "docs/limits.html", "docs/market.html", "docs/mechanism.html", "docs/mining.html", "docs/protocol.html", "docs/results.html", "docs/scan.html", "docs/validating.html", "docs.js", "fonts/jetbrains-mono-latin-400-normal.woff2", "fonts/space-grotesk-latin-400-normal.woff2", "fonts/space-grotesk-latin-500-normal.woff2", "fonts/space-grotesk-latin-700-normal.woff2", "home.js", "index.html", "judges.html", "lib/kit.js", "lib/model.js", "lib/puzzle.js", "lib/scan-core.js", "lib/score.js", "manifest.webmanifest", "play.html", "play.js", "scan.html", "scan.js", "site.css", "verify.html", "verify.js"];
self.addEventListener("install", (e) => e.waitUntil(caches.open(CACHE).then((c) => c.addAll(FILES)).then(() => self.skipWaiting())));
self.addEventListener("activate", (e) => e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k.startsWith("sieve-") && k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener("fetch", (e) => {
  if (e.request.method !== "GET" || new URL(e.request.url).origin !== location.origin) return;
  e.respondWith(fetch(e.request).then((r) => { if (r.ok) { const copy = r.clone(); caches.open(CACHE).then((c) => c.put(e.request, copy)); } return r; }).catch(async () => (await caches.match(e.request, { ignoreSearch: true })) ?? Response.error()));
});
