// Fails when a first visit has to load more script and style than agreed (T1023). Run after `npm run build`.
import { readdirSync, readFileSync } from "node:fs";
import { gzipSync } from "node:zlib";

/** kB after gzip for startup JS/CSS and each language's two text loads. */
const LIMIT = { start: 420, texts: 150, analysis: 80 };

const dist = new URL("../dist/", import.meta.url);
const size = (file) => gzipSync(readFileSync(new URL(file, dist))).length / 1000;
const page = readFileSync(new URL("index.html", dist), "utf8");
const start = [...page.matchAll(/(?:src|href)="\.\/(assets\/[^"]+\.(?:js|css))"/g)].map((m) => m[1]);
const manifest = page.match(/var f=(\{[^}]+\}),l="en"/)?.[1];
if (start.length < 2 || !manifest) throw new Error("index.html does not look as expected; update this script");
const texts = JSON.parse(manifest);
const assets = readdirSync(new URL("assets/", dist));
const analysis = Object.keys(texts).map((language) => {
  const files = assets.filter((file) => file.startsWith(`analysis-${language}-`) && file.endsWith(".json"));
  if (files.length !== 1) throw new Error(`Expected one Analysis text file for ${language}`);
  return `assets/${files[0]}`;
});

const total = start.reduce((sum, file) => sum + size(file), 0);
const largest = Math.max(...Object.values(texts).map(size));
const largestAnalysis = Math.max(...analysis.map(size));
for (const file of [...start, ...Object.values(texts), ...analysis]) console.log(`${size(file).toFixed(1).padStart(7)} kB  ${file}`);
console.log(`start ${total.toFixed(1)} of ${LIMIT.start} kB, startup texts ${largest.toFixed(1)} of ${LIMIT.texts} kB`);
console.log(`Analysis texts ${largestAnalysis.toFixed(1)} of ${LIMIT.analysis} kB`);
if (total > LIMIT.start || largest > LIMIT.texts || largestAnalysis > LIMIT.analysis) {
  console.error("Over the budget. Load the new part when it is needed: see src/views.ts.");
  process.exit(1);
}
