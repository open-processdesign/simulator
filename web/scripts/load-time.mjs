/**
 * Measures how long the built site takes to open and to have the engine ready (T1303).
 *
 *   npm run build && npm run load-time                        # dist/ of this folder
 *   npm run load-time -- ../old/web/dist dist                 # two builds, in turns on the same machine
 *   npm run load-time -- https://open-processdesign.github.io/simulator/
 *   RUNS=5 npm run load-time                                  # default 3
 *   MBPS=50 npm run load-time                                 # first visit with a line of 50 Mbit/s; default: both visits, as fast as it is
 *
 * Every run starts a browser with an empty profile: first visit, then the browser is closed and opened again for the
 * second visit, which finds everything in its caches. Prints the median of every number as a table and as JSON.
 * Needs Playwright's Chromium (`npx playwright install chromium`) or E2E_CHROME.
 * A folder is served from this machine with gzip, as GitHub Pages does; Python and its packages come from where the build says.
 */
import { createServer, request as ask } from "node:http";
import { connect, setDefaultAutoSelectFamily } from "node:net";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { cpus, tmpdir } from "node:os";
import { extname, join, normalize, resolve } from "node:path";
import { gzipSync } from "node:zlib";
import { chromium } from "@playwright/test";

const RUNS = Number(process.env.RUNS ?? 3);
const MBPS = Number(process.env.MBPS ?? 0);
// Node gives each address of a host 250 ms to answer; while this process packs a large file, that is too short.
setDefaultAutoSelectFamily(false);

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

/** A proxy through which all connections together get `mbps`; returns its address. Latency is not added. */
async function slowLine(mbps) {
  let free = 0;
  const pass = (from, to) => from.on("data", (chunk) => {
    const now = performance.now();
    free = Math.max(free, now) + (chunk.length * 8) / (mbps * 1000);
    from.pause();
    setTimeout(() => { to.write(chunk); from.resume(); }, free - now);
  }).on("end", () => setTimeout(() => to.end(), Math.max(0, free - performance.now()) + 1)).on("error", () => to.destroy());
  const proxy = createServer((request, response) => {
    // A new connection each time: a kept one may be closed by the other side just when it is used again.
    request.pipe(ask(request.url, { method: request.method, headers: request.headers, agent: false }, (answer) => {
      response.writeHead(answer.statusCode, answer.headers);
      pass(answer, response);
    }).on("error", () => response.destroy()));
  });
  proxy.on("connect", (request, client, head) => {
    const [host, port] = request.url.split(":");
    const server = connect(Number(port), host, () => {
      client.write("HTTP/1.1 200 OK\r\n\r\n");
      server.write(head);
      client.on("error", () => server.destroy()).pipe(server);
      pass(server, client);
    }).on("error", () => client.destroy());
  });
  await new Promise((done) => proxy.listen(0, "localhost", done));
  return { address: `http://localhost:${proxy.address().port}`, close: () => proxy.close() };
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
        if (data?.type === "kept") seen.kept = performance.now();
        if (data?.type === "failed") seen.failed = data.error;
      });
    }
  };
}

async function visit(profile, url, wait, proxy) {
  const context = await chromium.launchPersistentContext(profile, { ...(proxy && { proxy: { server: proxy.address, bypass: "<-loopback>" } }), executablePath: process.env.E2E_CHROME, viewport: { width: 1440, height: 900 }, locale: "en-US" });
  try {
    const page = context.pages()[0] ?? await context.newPage();
    const loaded = [];
    context.on("requestfinished", (request) => loaded.push(request));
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
      const python = /\.whl|pyodide|python_stdlib|engine[./-]/.test(request.url());
      // What the service worker hands over was already counted when it came from the network. Its own copy of the app's files comes later.
      if (response?.fromServiceWorker() || (request.serviceWorker() && !python)) continue;
      const { responseBodySize } = await request.sizes().catch(() => ({ responseBodySize: 0 }));
      if (python) engine += responseBodySize; else app += responseBodySize;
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
    const kept = proxy ? null : await page.waitForFunction(() => window.loadTime.kept, null, { timeout: 120_000 }).then((h) => h.jsonValue());
    return { "first paint, s": seen.paint / 1000, "page usable, s": usable / 1000, "engine ready, s": seen.engine / 1000, ...(kept && { "all loaded and stored on the device, s": kept / 1000 }),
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
const line = MBPS ? await slowLine(MBPS) : null;
const rows = new Map(sites.map((site) => [site, { first: [], second: [] }]));
for (let run = 0; run < RUNS; run++) {
  for (const site of sites) {
    const profile = mkdtempSync(join(tmpdir(), "load-time-"));
    try {
      rows.get(site).first.push(await visit(profile, site.url, !line, line));
      if (!line) rows.get(site).second.push(await visit(profile, site.url, false));
    } finally {
      rmSync(profile, { recursive: true, force: true });
    }
    const last = rows.get(site);
    console.error(`${site.target} run ${run + 1}: ${[...last.first.slice(-1), ...last.second.slice(-1)].map((r) => `${r["engine ready, s"].toFixed(1)} s`).join(", then ")}`);
  }
}
sites.forEach((site) => site.close());
line?.close();

console.log(`${cpus()[0]?.model}, ${cpus().length} threads; median of ${RUNS} runs${MBPS ? `, line of ${MBPS} Mbit/s` : ""}\n`);
const table = sites.flatMap((site) => (line ? ["first"] : ["first", "second"]).map((which) => [`${site.target}, ${which} visit`, medians(rows.get(site)[which])]));
const names = [...new Set(table.flatMap(([, values]) => Object.keys(values)))];
console.log(`| | ${table.map(([name]) => name).join(" | ")} |\n|---|${table.map(() => "---:|").join("")}`);
for (const name of names) console.log(`| ${name.trim()} | ${table.map(([, values]) => values[name] ?? "–").join(" | ")} |`);
console.log(`\n${JSON.stringify(Object.fromEntries(table))}`);
