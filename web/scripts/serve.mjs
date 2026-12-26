/** Serves a built site from this machine with gzip, as GitHub Pages does. Used by `load-time.mjs` and `try-site.mjs`. */
import { createServer } from "node:http";
import { readFileSync } from "node:fs";
import { extname, join, normalize } from "node:path";
import { gzipSync } from "node:zlib";

const TYPES = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css", ".json": "application/json",
  ".svg": "image/svg+xml", ".wasm": "application/wasm", ".webmanifest": "application/manifest+json" };

/** Serves a built site; returns its address. */
export async function serve(folder) {
  const kept = new Map();
  const server = createServer((request, response) => {
    const path = normalize(decodeURIComponent(new URL(request.url, "http://x").pathname));
    const file = join(folder, path.endsWith("/") ? `${path}index.html` : path);
    try {
      if (!kept.has(file)) {
        const type = TYPES[extname(file)];
        const data = readFileSync(file);
        kept.set(file, { type: type ?? "application/octet-stream", data: type ? gzipSync(data) : data, packed: Boolean(type) });
      }
      const { type, data, packed } = kept.get(file);
      response.writeHead(200, { "content-type": type, "content-length": data.length, "cache-control": "max-age=600", ...(packed && { "content-encoding": "gzip" }) });
      response.end(data);
    } catch {
      response.writeHead(404).end();
    }
  });
  await new Promise((done) => server.listen(0, "localhost", done));
  return { url: `http://localhost:${server.address().port}/`, close: () => server.close() };
}
