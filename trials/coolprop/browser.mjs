/**
 * Start of the engine in Chrome, from the real addresses (jsDelivr, PyPI), without and with CoolProp (T1325). Run from `web/`:
 *   npx vite build --outDir /tmp/today && VITE_WHEELS=<the wheels of versions.ts, then CoolProp's> npx vite build --outDir /tmp/coolprop
 *   node ../trials/coolprop/browser.mjs /tmp/today /tmp/coolprop [runs]
 * First visit: an empty profile. Second visit: the same page again, once the site has kept its compiled engine.
 */
import { createRequire } from "node:module";
import { spawn } from "node:child_process";
import { setTimeout as sleep } from "node:timers/promises";

const { chromium } = createRequire(`${process.cwd()}/package.json`)("@playwright/test");
const [today, coolprop, runs = "3"] = process.argv.slice(2);
const variants = [["today", today, 4181], ["with CoolProp", coolprop, 4182]];
const servers = variants.map(([, dir, port]) => spawn("npx", ["vite", "preview", "--outDir", dir, "--port", String(port), "--strictPort"], { stdio: "ignore", detached: true }));
await sleep(4000);

const rows = {};
const add = (key, step, value) => ((rows[step] ??= {})[key] ??= []).push(value);
const browser = await chromium.launch();
try {
  for (let run = 0; run < Number(runs); run += 1) {
    for (const [name, , port] of variants) {
      const context = await browser.newContext({ locale: "en-US" });
      const page = await context.newPage();
      for (const visit of ["first", "second"]) {
        await page.goto(`http://localhost:${port}/engine-test.html`);
        await page.locator("tbody tr td", { hasText: /^total$/ }).waitFor({ timeout: 180_000 });
        for (const [step, value] of await page.locator("tbody tr").evaluateAll((r) => r.map((x) => [...x.children].map((c) => c.textContent)))) {
          const number = Number(value.replace(/[ s,]/g, ""));
          add(`${name}, ${visit}`, step, step.includes("MiB") ? Math.round(number * 1000) : number);
        }
        if (visit === "first") await sleep(20_000);
      }
      await context.close();
    }
  }
} finally {
  await browser.close();
  for (const s of servers) process.kill(-s.pid);
}
const keys = ["today, first", "with CoolProp, first", "today, second", "with CoolProp, second"];
const median = (v) => [...v].sort((a, b) => a - b)[Math.floor(v.length / 2)];
console.log(`Chrome, median (smallest–largest) of ${runs} runs, s or MiB\n\n| Step | ${keys.join(" | ")} |\n|---|---|---|---|---|`);
for (const [step, of] of Object.entries(rows)) console.log(`| ${step} | ${keys.map((k) => (of[k] ? `${median(of[k])} (${Math.min(...of[k])}–${Math.max(...of[k])})` : "–")).join(" | ")} |`);
