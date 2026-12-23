import type { BytecodeStore } from "@/engine/bytecode";

const ADDRESS = "https://bytecode.invalid/";

/** Keeps the compiled engine in the engine's cache, under a hash of the engine's own source text. */
export async function bytecodeStore(cacheName: string, sources: Record<string, string>): Promise<BytecodeStore | undefined> {
  if (!("caches" in globalThis) || !crypto.subtle || typeof CompressionStream === "undefined") return undefined;
  const text = JSON.stringify(Object.entries(sources).sort());
  const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text)));
  const key = ADDRESS + [...digest].map((b) => b.toString(16).padStart(2, "0")).join("");
  return {
    async load() {
      const hit = await (await caches.open(cacheName)).match(key);
      if (!hit?.body) return null;
      return new Uint8Array(await new Response(hit.body.pipeThrough(new DecompressionStream("gzip"))).arrayBuffer());
    },
    async save(data) {
      const cache = await caches.open(cacheName);
      const packed = new Blob([data as BlobPart]).stream().pipeThrough(new CompressionStream("gzip"));
      await cache.put(key, new Response(packed));
      for (const old of await cache.keys()) if (old.url.startsWith(ADDRESS) && old.url !== key) await cache.delete(old);
    },
  };
}
