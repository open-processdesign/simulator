/**
 * Compares the three steps of detail of the 3D plant (T1551): `node scripts/plant-speed.mjs dist`.
 *
 * At every step the same turn around the same plant is drawn, picture after picture, each finished before the next begins; the steps follow
 * each other in both directions, so that a machine that gets slower or faster does not favour one. Nothing else runs beside it.
 * The numbers belong to the machine; without a graphics card the processor draws.
 */
import { resolve } from "node:path";
import { chromium } from "@playwright/test";
import { largePlant } from "../src/test/largePlant.ts";
import { serve } from "./serve.mjs";

const site = await serve(resolve(process.argv[2] ?? "dist"));
const browser = await chromium.launch({ args: ["--enable-unsafe-swiftshader", "--use-angle=swiftshader"] });
const DESKTOP = { viewport: { width: 1440, height: 900 } }, PHONE = { viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true };
const PICTURES = 12, ORDER = [0, 1, 2, 2, 1, 0, 0, 1, 2];
const middle = (list) => [...list].sort((a, b) => a - b)[Math.floor(list.length / 2)];
let bad = 0;

console.log("SPEED | window | units | detail | drawn at | triangles | draw calls | ms per picture, middle of 36 | middles of the three turns");
for (const [name, options, sections, slower] of [["desktop", DESKTOP, 5, 1], ["desktop", DESKTOP, 10, 1], ["desktop", DESKTOP, 20, 1], ["phone", PHONE, 5, 4], ["phone", PHONE, 10, 4]]) {
  const context = await browser.newContext(options), page = await context.newPage();
  page.setDefaultTimeout(180_000);
  await page.goto(site.url);
  const doc = largePlant(sections);
  if (options === DESKTOP) await page.getByRole("button", { name: "File", exact: true }).click();
  await page.locator('input[type="file"][accept*="json"]').first().setInputFiles({ name: "plant.opd.json", mimeType: "application/json", buffer: Buffer.from(JSON.stringify(doc)) });
  await page.evaluate(() => { location.hash = "#/results/plant"; });
  await page.locator("main canvas").first().waitFor();
  await page.waitForTimeout(1500);
  await (await context.newCDPSession(page)).send("Emulation.setCPUThrottlingRate", { rate: slower });
  const turns = [[], [], []];
  for (const detail of ORDER) {
    turns[detail].push(await page.evaluate(({ detail, pictures }) => {
      const ask = { detail, pictures };
      document.querySelector("main canvas").dispatchEvent(new CustomEvent("plant-measure", { detail: ask }));
      return ask.answer;
    }, { detail, pictures: PICTURES }));
  }
  const cost = turns.map((own) => middle(own.flatMap((turn) => turn.times)));
  turns.forEach((own, detail) => console.log(`SPEED | ${name} | ${doc.units.length} | ${detail} | ${own[0].width} × ${own[0].height} | ${own[0].triangles} | ${own[0].calls} | ${cost[detail].toFixed(0)} | ${own.map((turn) => middle(turn.times).toFixed(0)).join(", ")}`));
  if (cost[1] > cost[0] * 1.1 || cost[2] > cost[1] * 1.1) { bad++; console.log(`SPEED | ${name}, ${doc.units.length} units: a lower detail is slower`); }
  await context.close();
}
await browser.close();
site.close();
process.exit(bad ? 1 : 0);
