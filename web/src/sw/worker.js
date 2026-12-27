/**
 * Service worker (T173): the app opens and calculates without a network once it has been used online.
 * The build fills in the three constants (`sw/plugin.ts`). Plain JavaScript, served as `sw.js`.
 *
 * - Pages come from the network when it answers, so a new version shows at once.
 * - Files of the app have a hash in their name and come from the cache first.
 * - Python, its packages and the wheels have a version in their address: cache first as well. The engine
 *   worker adds what it loaded before this worker was in charge (`sw/engineCache.ts`).
 */
const VERSION = __VERSION__;
const FILES = __FILES__;
const ENGINE = __ENGINE__; // { cache: string, from: string[] }

const FROM = ENGINE.from.map((url) => new URL(url, self.registration.scope).href);
const SHELL = `opd-shell-${VERSION}`;
const PAGE_WAIT = 4000;

self.addEventListener("install", (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(SHELL);
    await cache.addAll(FILES.map((file) => new Request(file, { cache: "reload" })));
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    const names = await caches.keys();
    // The version before stays: a page that is still open may load its files later.
    const shells = names.filter((name) => name.startsWith("opd-shell-") && name !== SHELL);
    const old = [...shells.slice(0, -1), ...names.filter((name) => name.startsWith("opd-engine-") && name !== ENGINE.cache)];
    await Promise.all(old.map((name) => caches.delete(name)));
    await self.clients.claim();
  })());
});

async function page(request) {
  const saved = async () => (await caches.open(SHELL)).match("./");
  const timeout = new AbortController();
  const timer = setTimeout(() => timeout.abort(), PAGE_WAIT);
  try {
    const answer = await fetch(request.url, { signal: timeout.signal, cache: "no-cache" });
    return answer.ok ? answer : (await saved()) ?? answer;
  } catch {
    return (await saved()) ?? Response.error();
  } finally {
    clearTimeout(timer);
  }
}

async function engine(request) {
  const cache = await caches.open(ENGINE.cache);
  const hit = await cache.match(request.url, { ignoreVary: true });
  if (hit) return hit;
  const answer = await fetch(request);
  // A full disk must not stop the engine.
  if (answer.status === 200 && answer.type !== "opaque") await cache.put(request.url, answer.clone()).catch(() => {});
  return answer;
}

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;
  if (FROM.some((start) => request.url.startsWith(start))) return event.respondWith(engine(request));
  const url = new URL(request.url);
  const scope = new URL(self.registration.scope);
  if (url.origin !== scope.origin || !url.pathname.startsWith(scope.pathname)) return;
  const home = url.pathname === scope.pathname || url.pathname === `${scope.pathname}index.html`;
  if (request.mode === "navigate") {
    if (home) event.respondWith(page(request));
    return;
  }
  event.respondWith(caches.match(request.url, { ignoreVary: true }).then(async (hit) => {
    if (hit) return hit;
    const answer = await fetch(request);
    // Files of the app that are not in the list, such as the texts of a further language, are kept once they are used.
    if (answer.status === 200 && url.pathname.startsWith(`${scope.pathname}assets/`)) await (await caches.open(SHELL)).put(request.url, answer.clone()).catch(() => {});
    return answer;
  }));
});
