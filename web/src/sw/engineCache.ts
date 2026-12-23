/**
 * Runs in the engine worker once the engine works: puts what it loaded into the engine's cache (T173).
 * On the first visit the service worker starts too late to see those files. They are still in the
 * browser's own cache, so this normally costs no second download.
 */
export async function keepEngine(cacheName: string, from: string[]): Promise<boolean> {
  if (!("caches" in globalThis)) return false;
  try {
    const cache = await caches.open(cacheName);
    const loaded = performance.getEntriesByType("resource").map((entry) => entry.name);
    const urls = [...new Set([...loaded, ...from.filter((url) => url.endsWith(".whl"))])]
      .filter((url) => from.some((start) => url.startsWith(start)));
    const missing = [];
    for (const url of urls) if (!(await cache.match(url, { ignoreVary: true }))) missing.push(url);
    await cache.addAll(missing);
    return urls.length > 0;
  } catch {
    return false; // no room, private window or no network: the app works as before
  }
}
