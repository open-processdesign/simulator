/**
 * Runs in the engine worker once the engine works: puts what it loaded into the engine's cache (T173).
 * On the first visit the service worker starts too late to see those files. They are still in the
 * browser's own cache, so this normally costs no second download. What an earlier version of the site kept goes.
 *
 * @param from starts of the addresses that belong to the engine
 * @param later addresses that the engine may still ask for
 */
export async function keepEngine(cacheName: string, from: string[], later: string[]): Promise<boolean> {
  if (!("caches" in globalThis)) return false;
  try {
    const cache = await caches.open(cacheName);
    const loaded = performance.getEntriesByType("resource").map((entry) => entry.name);
    const urls = [...new Set([...loaded.filter((url) => from.some((start) => url.startsWith(start))), ...later])];
    const missing = [];
    for (const url of urls) if (!(await cache.match(url, { ignoreVary: true }))) missing.push(url);
    await cache.addAll(missing);
    for (const { url } of await cache.keys()) if (!urls.includes(url)) await cache.delete(url);
    return urls.length > 0;
  } catch {
    return false; // no room, private window or no network: the app works as before
  }
}
