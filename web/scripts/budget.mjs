// Fails when a first visit has to load more script and style than agreed (T1023). Run after `npm run build`.
import { readFileSync } from "node:fs";
import { gzipSync } from "node:zlib";

/** kB after gzip: what index.html loads at once, and the texts of one language. Raise a limit only on purpose. */
const LIMIT = { start: 420, texts: 150 };

const dist = new URL("../dist/", import.meta.url);
const size = (file) => gzipSync(readFileSync(new URL(file, dist))).length / 1000;
const page = readFileSync(new URL("index.html", dist), "utf8");
const start = [...page.matchAll(/(?:src|href)="\.\/(assets\/[^"]+\.(?:js|css))"/g)].map((m) => m[1]);
const texts = [...page.matchAll(/"(assets\/(?:en|tr)-[^"]+\.js)"/g)].map((m) => m[1]);
if (start.length < 2 || texts.length !== 2) throw new Error("index.html does not look as expected; update this script");

const total = start.reduce((sum, file) => sum + size(file), 0);
const largest = Math.max(...texts.map(size));
for (const file of [...start, ...texts]) console.log(`${size(file).toFixed(1).padStart(7)} kB  ${file}`);
console.log(`start ${total.toFixed(0)} of ${LIMIT.start} kB, texts ${largest.toFixed(0)} of ${LIMIT.texts} kB`);
if (total > LIMIT.start || largest > LIMIT.texts) {
  console.error("Over the budget. Load the new part when it is needed: see src/views.ts.");
  process.exit(1);
}
