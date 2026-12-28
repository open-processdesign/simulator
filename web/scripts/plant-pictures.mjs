/**
 * Takes pictures of the plant in three dimensions, for people to look at (T1544): no test says whether a drawing looks right.
 *
 *   node scripts/plant-pictures.mjs dist shots              # a build of this folder
 *   node scripts/plant-pictures.mjs https://… shots         # a site
 *
 * Every picture is of a new visitor who opens an example, runs it and opens the 3D plant. Controls that a version does not have are left out.
 * Needs Playwright's Chromium; WebGL is drawn in software, so nothing here says how fast the view is.
 */
import { mkdirSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { chromium } from "@playwright/test";
import { textsOf } from "../src/i18n/plugin.ts";
import { serve } from "./serve.mjs";

const [target, folder = "shots"] = process.argv.slice(2);
const site = /^https?:/.test(target) ? { url: target, close() {} } : await serve(resolve(target));
const texts = { en: textsOf("en").all, tr: textsOf("tr").all };
const say = (key, language) => key.split(".").reduce((node, part) => node?.[part], texts[language]);
const titleOf = (id) => JSON.parse(readFileSync(new URL(`../../examples/${id}.opd.json`, import.meta.url), "utf8")).name;

const HDA = "hda-chemcad-validation", PHONE = { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true };
/** name, example, language, what to press (keys of texts), what to choose, unit to select, settings of the window */
const PICTURES = [
  ["hda-light", HDA, "tr"],
  ["hda-dark", HDA, "tr", ["plant3d.dark"]],
  ["hda-english", HDA, "en"],
  ["hda-phone", HDA, "tr", [], {}, null, PHONE],
  ["hda-selected", HDA, "tr", [], {}, "T-15"],
  ["hda-temperature", HDA, "tr", ["plant3d.flow"], { "plant3d.colour": "temperature" }],
  ["hda-glass-dark", HDA, "tr", ["plant3d.dark"], { "plant3d.view.title": "glass" }],
  ["hda-cut", HDA, "en", [], { "plant3d.view.title": "cut" }],
  ["hda-compare", HDA, "tr", ["plant3d.compare"]],
  ["hda-walk", HDA, "tr", ["plant3d.walk"]],
  ["absorber", "acetone-absorber-stripper", "tr"],
  ["butanol", "butanol-water-decanter", "en"],
  ["soda", "baking-soda-carbonation", "tr"],
];

mkdirSync(folder, { recursive: true });
const browser = await chromium.launch({ args: ["--enable-unsafe-swiftshader", "--use-angle=swiftshader"] });
let bad = 0;
async function take([name, id, language, press = [], choose = {}, unit = null, settings = {}], again = true) {
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, ...settings });
  await context.addInitScript((l) => localStorage.setItem("opd.language", l), language);
  const page = await context.newPage();
  page.setDefaultTimeout(60_000);
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  try {
    await page.goto(site.url);
    await page.getByRole("button", { name: say("file.menu", language), exact: true }).click();
    await page.getByRole("menuitem", { name: titleOf(id), exact: true }).click();
    const skip = page.getByRole("button", { name: say("tour.skip", language), exact: true });
    if (await skip.isVisible()) await skip.click();
    const run = page.getByRole("button", { name: say("actions.run", language), exact: true });
    await run.and(page.locator(":enabled")).click();
    await page.getByTestId("run-state").filter({ hasText: say("status_bar.converged", language) }).waitFor();
    await page.evaluate(() => { location.hash = "#/results/plant"; });
    await page.locator("main canvas").first().waitFor();
    for (const key of press) {
      const button = page.getByRole("button", { name: say(key, language), exact: true });
      if (say(key, language) && (await button.count())) await button.click();
      else return;
    }
    for (const [key, value] of Object.entries(choose)) {
      const list = page.getByRole("combobox", { name: say(key, language), exact: true });
      if (say(key, language) && (await list.count())) await list.selectOption(value);
      else return;
    }
    if (unit) {
      const row = page.getByRole("button", { name: new RegExp(`^${unit}\\b`) }).and(page.locator("table button"));
      if (!(await row.count())) return;
      await row.first().click();
    }
    await page.locator("main canvas").first().scrollIntoViewIfNeeded();
    await page.waitForTimeout(3000);
    await page.screenshot({ path: `${folder}/${name}.png` });
    await page.locator("main canvas").first().screenshot({ path: `${folder}/${name}-view.png` });
    console.log(`${name}: taken${errors.length ? `, but: ${errors.join("; ")}` : ""}`);
  } catch (error) {
    // The site may have been replaced by a new version meanwhile.
    if (again) { console.log(`${name}: once more`); await context.close(); return take([name, id, language, press, choose, unit, settings], false); }
    bad++;
    console.log(`${name}: ${String(error.message).slice(0, 400)}`);
    await page.screenshot({ path: `${folder}/${name}-failed.png` }).catch(() => {});
  } finally {
    await context.close();
  }
}
const queue = [...PICTURES];
await Promise.all([1, 2, 3].map(async () => { for (let p; (p = queue.shift()); ) await take(p); }));
await browser.close();
site.close();
process.exit(bad ? 1 : 0);
