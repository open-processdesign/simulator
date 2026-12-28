import { expect, test, type Browser } from "@playwright/test";
import { largePlant } from "../src/test/largePlant";
import { watchErrors } from "./app";

// T1551. Measures, and holds only what must not break: the numbers belong to a machine without a graphics card and are in the log and in docs/PLANT_3D_SPEED.md.
test.use({ launchOptions: { args: ["--enable-unsafe-swiftshader", "--use-angle=swiftshader", "--enable-precise-memory-info"] } });
test.describe.configure({ mode: "serial" });

const DESKTOP = { viewport: { width: 1440, height: 900 } };
/** A phone as far as a browser can pretend: its window, its touch and a processor four times slower. Its graphics chip cannot be imitated. */
const PHONE = { viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true };

async function measure(browser: Browser, sections: number, name: string, options: typeof DESKTOP, slower: number) {
  const context = await browser.newContext({ ...options, locale: "en-US", baseURL: "http://localhost:4173/" }), page = await context.newPage(), errors = watchErrors(page);
  const cdp = await context.newCDPSession(page), doc = largePlant(sections);
  await page.goto("./");
  if (options === DESKTOP) await page.getByRole("button", { name: "File", exact: true }).click();
  await page.locator('input[type="file"][accept*="json"]').first().setInputFiles({ name: "plant.opd.json", mimeType: "application/json", buffer: Buffer.from(JSON.stringify(doc)) });
  const picture = page.getByRole("application", { name: /^Plant in three dimensions/ });
  // Once to have the engine and three.js; the second time is measured.
  await page.goto("./#/results/plant");
  await expect(picture).toBeVisible({ timeout: 150_000 });
  await page.goto("./#/results/summary");
  await expect(page.locator("canvas")).toHaveCount(0);
  const heap = async () => {
    await cdp.send("HeapProfiler.collectGarbage");
    return ((await cdp.send("Runtime.getHeapUsage")) as { usedSize: number }).usedSize / 1e6;
  };
  const before = await heap();
  await cdp.send("Emulation.setCPUThrottlingRate", { rate: slower });
  const start = Date.now();
  await page.goto("./#/results/plant");
  await expect(picture).toBeVisible({ timeout: 120_000 });
  await page.evaluate(() => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done))));
  const opened = Date.now() - start;
  // Turning the plant with a key held down: every picture is drawn anew.
  await picture.focus();
  await page.evaluate(() => {
    const frames: { at: number; detail: string }[] = ((window as unknown as { frames: unknown }).frames = []);
    const stage = document.querySelector<HTMLElement>("[data-detail]")!;
    const tick = (at: number) => { frames.push({ at, detail: stage.dataset.detail! }); if (frames.length < 5000) requestAnimationFrame(tick); };
    requestAnimationFrame(tick);
  });
  await page.keyboard.down("ArrowRight");
  await page.waitForTimeout(12_000);
  await page.keyboard.up("ArrowRight");
  const frames = await page.evaluate(() => (window as unknown as { frames: { at: number; detail: string }[] }).frames);
  const speed = ["0", "1", "2"].map((detail) => {
    const own = frames.filter((f) => f.detail === detail);
    return own.length > 2 ? `${(((own.length - 1) * 1000) / (own[own.length - 1].at - own[0].at)).toFixed(1)}` : "–";
  });
  await cdp.send("Emulation.setCPUThrottlingRate", { rate: 1 });
  const after = await heap();
  console.log(`SPEED | ${name} | ${doc.units.length} units, ${doc.streams.length} streams | opened in ${opened} ms | pictures per second at detail 0 / 1 / 2: ${speed.join(" / ")} | ends at detail ${frames[frames.length - 1].detail} | heap ${before.toFixed(0)} to ${after.toFixed(0)} MB`);
  expect(errors).toEqual([]);
  expect(opened).toBeLessThan(60_000);
  // This machine is slow at every size, so the detail must have been lowered.
  expect(frames[frames.length - 1].detail).toBe("2");
  expect(after - before).toBeLessThan(200);
  await context.close();
}

for (const sections of [5, 10, 20]) test(`turns a plant of ${largePlant(sections).units.length} units`, ({ browser }) => measure(browser, sections, "desktop 1440 × 900", DESKTOP, 1));
test("turns a plant on an imitated phone", async ({ browser }) => {
  await measure(browser, 5, "phone 390 × 844 at 3×, processor 4× slower", PHONE, 4);
  await measure(browser, 10, "phone 390 × 844 at 3×, processor 4× slower", PHONE, 4);
});
