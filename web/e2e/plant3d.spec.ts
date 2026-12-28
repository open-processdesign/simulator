import { expect, test, type Page } from "@playwright/test";
import { openExample, run, watchErrors } from "./app";

// The machine of the tests has no graphics card; Chrome draws WebGL in software only when asked.
test.use({ launchOptions: { args: ["--enable-unsafe-swiftshader", "--use-angle=swiftshader"] } });

const picture = (page: Page) => page.getByRole("img", { name: /^Plant in three dimensions/ });

/** Kinds of colour in the picture: an empty canvas has one. */
export const colours = (page: Page) => picture(page).screenshot().then(async (png) => page.evaluate(async (data) => {
  const image = await createImageBitmap(await (await fetch(`data:image/png;base64,${data}`)).blob());
  const canvas = new OffscreenCanvas(image.width, image.height), pen = canvas.getContext("2d")!;
  pen.drawImage(image, 0, 0);
  const { data: bytes } = pen.getImageData(0, 0, image.width, image.height), seen = new Set<number>();
  for (let k = 0; k < bytes.length; k += 4) seen.add(((bytes[k] >> 3) << 10) | ((bytes[k + 1] >> 3) << 5) | (bytes[k + 2] >> 3));
  return seen.size;
}, png.toString("base64")));

test("the plant opens in three dimensions, and three.js comes only then (T1542)", async ({ page }) => {
  const errors = watchErrors(page), files: string[] = [];
  page.on("request", (r) => { if (r.url().includes("PlantSection")) files.push(r.url()); });
  await page.goto("./");
  await openExample(page, "HDA benzene plant — CHEMCAD-validated case");
  await run(page);
  await page.goto("./#/results/streams");
  await expect(page.getByRole("table", { name: "Stream table" }).first()).toBeVisible();
  expect(files).toEqual([]);

  await page.goto("./#/results/plant");
  await expect(picture(page)).toBeVisible({ timeout: 60_000 });
  await expect(page.getByText("Concept drawing, not for construction")).toBeVisible();
  await expect(page.getByRole("table", { name: "Dimensions of the equipment" }).getByRole("rowheader", { name: /^T-15 · condenser/ })).toBeVisible();
  expect(files.length).toBe(1);
  expect(await colours(page)).toBeGreaterThan(12);
  expect(errors).toEqual([]);
});

test("opening and closing the plant ten times keeps the memory (T1542)", async ({ page }) => {
  const errors = watchErrors(page), warnings: string[] = [];
  page.on("console", (m) => { if (/WebGL contexts/i.test(m.text())) warnings.push(m.text()); });
  await page.goto("./");
  await openExample(page, "HDA benzene plant — CHEMCAD-validated case");
  const cdp = await page.context().newCDPSession(page);
  const heap = async () => {
    await cdp.send("HeapProfiler.collectGarbage");
    await cdp.send("HeapProfiler.collectGarbage");
    return ((await cdp.send("Runtime.getHeapUsage")) as { usedSize: number }).usedSize / 1e6;
  };
  const visit = async () => {
    await page.goto("./#/results/plant");
    await expect(picture(page)).toBeVisible({ timeout: 120_000 });
    await page.goto("./#/results/summary");
    await expect(page.locator("canvas")).toHaveCount(0);
  };
  await visit();
  await visit();
  const before = await heap();
  for (let k = 0; k < 10; k++) await visit();
  const after = await heap();
  console.log(`heap after 2 visits ${before.toFixed(1)} MB, after 12 ${after.toFixed(1)} MB`);
  expect(after - before).toBeLessThan(3);
  expect(warnings).toEqual([]);
  expect(errors).toEqual([]);
});
