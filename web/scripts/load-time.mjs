/**
 * Measures how long the built site takes to open and to have the engine ready (T1303).
 *
 *   npm run build && npm run load-time                        # dist/ of this folder
 *   npm run load-time -- ../old/web/dist dist                 # two builds, in turns on the same machine
 *   npm run load-time -- https://open-processdesign.github.io/simulator/
 *   RUNS=5 npm run load-time                                  # default 3
 *
 * Every run starts a browser with an empty profile: first visit, then the browser is closed and opened again for the
 * second visit, which finds everything in its caches. Prints the median of every number as a table and as JSON.
 * Needs Playwright's Chromium (`npx playwright install chromium`) or E2E_CHROME.
 * A folder is served from this machine with gzip, as GitHub Pages does; Python and its packages come from where the build says.
 */
import { createServer } from "node:http";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { cpus, tmpdir } from "node:os";
import { extname, join, normalize, resolve } from "node:path";
import { gzipSync } from "node:zlib";
import { chromium } from "@playwright/test";

const RUNS = Number(process.env.RUNS ?? 3);
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css", ".json": "application/json",
  ".svg": "image/svg+xml", ".wasm": "application/wasm", ".webmanifest": "application/manifest+json" };

/** Serves a built site; returns its address. */
async function serve(folder) {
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

/** In the page: when the engine's messages arrive, on the clock of the page. */
function record() {
  const seen = (window.loadTime = { steps: [], timings: [] });
  const Original = window.Worker;
  window.Worker = class extends Original {
    constructor(url, options) {
      super(url, options);
      this.addEventListener("message", ({ data }) => {
        if (data?.type === "ready") Object.assign(seen, { engine: performance.now(), timings: data.timings });
        if (data?.type === "kept") seen.kept = true;
        if (data?.type === "failed") seen.failed = data.error;
      });
    }
  };
}

async function visit(profile, url, wait) {
  const context = await chromium.launchPersistentContext(profile, { executablePath: process.env.E2E_CHROME, viewport: { width: 1440, height: 900 }, locale: "en-US" });
  try {
    const page = context.pages()[0] ?? await context.newPage();
    const loaded = [];
    page.on("requestfinished", (request) => loaded.push(request));
    await page.addInitScript(record);
    await page.goto(url);
    await page.getByRole("button", { name: "File", exact: true }).waitFor();
    const usable = await page.evaluate(() => performance.now());
    await page.waitForFunction(() => window.loadTime.engine || window.loadTime.failed, null, { timeout: 240_000, polling: 50 });
    const seen = await page.evaluate(() => ({ ...window.loadTime, paint: performance.getEntriesByName("first-contentful-paint")[0]?.startTime }));
    if (seen.failed) throw new Error(seen.failed);
    let app = 0, engine = 0;
    for (const request of loaded) {
      const response = await request.response();
      if (request.serviceWorker() || response?.fromServiceWorker()) continue;
      const { responseBodySize } = await request.sizes().catch(() => ({ responseBodySize: 0 }));
      if (/\.whl|pyodide|python_stdlib|engine-/.test(request.url())) engine += responseBodySize; else app += responseBodySize;
    }
    if (wait) {
      // The second visit is only a fair one when this one has put everything away.
      await page.waitForFunction(() => window.loadTime.kept && navigator.serviceWorker.controller, null, { timeout: 120_000 });
      let before = -1;
      for (let i = 0; i < 60; i++) {
        const used = await page.evaluate(async () => (await navigator.storage.estimate()).usage);
        if (used === before) break;
        before = used;
        await page.waitForTimeout(3000);
      }
    }
    return { "first paint, s": seen.paint / 1000, "page usable, s": usable / 1000, "engine ready, s": seen.engine / 1000,
      ...Object.fromEntries(seen.timings.map((t) => [`  ${t.step}, s`, t.ms / 1000])),
      "app download, MB": app / 1e6, "engine download, MB": engine / 1e6 };
  } finally {
    await context.close();
  }
}

const median = (values) => { const v = [...values].sort((a, b) => a - b), m = v.length >> 1; return v.length % 2 ? v[m] : (v[m - 1] + v[m]) / 2; };
const medians = (rows) => Object.fromEntries([...new Set(rows.flatMap(Object.keys))].map((key) => [key, Number(median(rows.map((r) => r[key] ?? 0)).toFixed(2))]));

const targets = process.argv.slice(2).length ? process.argv.slice(2) : ["dist"];
const sites = await Promise.all(targets.map(async (target) => (/^https?:/.test(target) ? { target, url: target, close() {} } : { target, ...(await serve(resolve(target))) })));
const rows = new Map(sites.map((site) => [site, { first: [], second: [] }]));
for (let run = 0; run < RUNS; run++) {
  for (const site of sites) {
    const profile = mkdtempSync(join(tmpdir(), "load-time-"));
    try {
      rows.get(site).first.push(await visit(profile, site.url, true));
      rows.get(site).second.push(await visit(profile, site.url, false));
    } finally {
      rmSync(profile, { recursive: true, force: true });
    }
    const last = rows.get(site);
    console.error(`${site.target} run ${run + 1}: ${last.first.at(-1)["engine ready, s"].toFixed(1)} s, then ${last.second.at(-1)["engine ready, s"].toFixed(1)} s`);
  }
}
sites.forEach((site) => site.close());

console.log(`${cpus()[0]?.model}, ${cpus().length} threads; median of ${RUNS} runs\n`);
const table = sites.flatMap((site) => ["first", "second"].map((which) => [`${site.target}, ${which} visit`, medians(rows.get(site)[which])]));
const names = [...new Set(table.flatMap(([, values]) => Object.keys(values)))];
console.log(`| | ${table.map(([name]) => name).join(" | ")} |\n|---|${table.map(() => "---:|").join("")}`);
for (const name of names) console.log(`| ${name.trim()} | ${table.map(([, values]) => values[name] ?? "–").join(" | ")} |`);
console.log(`\n${JSON.stringify(Object.fromEntries(table))}`);
