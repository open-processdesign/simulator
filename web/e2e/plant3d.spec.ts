import { readFile } from "node:fs/promises";
import { expect, test, type Page } from "@playwright/test";
import { openExample, run, watchErrors } from "./app";

// The machine of the tests has no graphics card; Chrome draws WebGL in software only when asked.
test.use({ launchOptions: { args: ["--enable-unsafe-swiftshader", "--use-angle=swiftshader"] } });
test.skip(({ browserName }) => browserName !== "chromium", "Needs WebGL drawn in software and the Chrome debugging protocol. Look at the plant in Firefox and Safari by hand.");

const picture = (page: Page) => page.getByRole("application", { name: /^Plant in three dimensions/ });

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
  expect(files.filter((f) => f.endsWith(".js")).length).toBe(1); // its style sheet comes with it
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

test("the plant is explored by pointer, keys and touch (T1545, T1547)", async ({ page }) => {
  const errors = watchErrors(page);
  await page.goto("./");
  await openExample(page, "Benzene-toluene flash drum");
  await run(page);
  await page.goto("./#/results/plant");
  await expect(picture(page)).toBeVisible({ timeout: 60_000 });
  const panel = page.getByRole("region", { name: "Selected in the plant" }), tag = page.locator(".plant-label", { hasText: "F-101" });
  // A click on the drum, below its name.
  await picture(page).scrollIntoViewIfNeeded();
  const name = (await tag.boundingBox())!, area = (await picture(page).boundingBox())!;
  await page.mouse.click(name.x + name.width / 2, name.y + name.height + area.height * 0.12);
  await expect(panel.getByRole("heading", { level: 2 })).toContainText("F-101");
  const duty = await panel.getByText("Duty", { exact: true }).locator("xpath=following-sibling::dd[1]").innerText();
  expect(duty).toMatch(/\d/);
  await expect(tag).toHaveAttribute("data-chosen", "");
  await page.keyboard.press("Escape");
  await expect(panel).toHaveCount(0);

  // The arrows turn the plant: the name moves on the screen. Home brings everything back.
  await picture(page).focus();
  await page.keyboard.down("ArrowRight");
  await expect.poll(async () => Math.abs((await tag.boundingBox())!.x - name.x)).toBeGreaterThan(8);
  await page.keyboard.up("ArrowRight");
  await page.keyboard.press("Home");
  await expect.poll(async () => Math.abs((await tag.boundingBox())!.x - name.x)).toBeLessThan(2);

  // Moving the drum by the pointer keeps it with the project; undo takes it back.
  await page.getByRole("button", { name: "Move equipment" }).click();
  const start = (await tag.boundingBox())!, from: [number, number] = [start.x + start.width / 2, start.y + start.height + area.height * 0.12];
  await page.mouse.move(...from);
  await page.mouse.down();
  await page.mouse.move(from[0] + 60, from[1] + 10, { steps: 4 });
  await page.mouse.move(from[0] + 140, from[1] + 20, { steps: 4 });
  await page.mouse.up();
  await expect(page.getByRole("button", { name: "Put all back" })).toBeEnabled();
  await page.getByRole("button", { name: "Put all back" }).click();
  await expect(page.getByRole("button", { name: "Put all back" })).toBeDisabled();

  await page.getByRole("button", { name: "Walk", exact: true }).click();
  const ahead = page.getByRole("button", { name: "Ahead" }), before = await picture(page).screenshot();
  await ahead.hover();
  await page.mouse.down();
  await page.waitForTimeout(700);
  await page.mouse.up();
  expect((await picture(page).screenshot()).equals(before)).toBe(false);
  expect(errors).toEqual([]);
});

test("colours show a result with its scale, and the flow follows the setting of the system (T1548)", async ({ page }) => {
  const errors = watchErrors(page);
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("./");
  await openExample(page, "HDA benzene plant — CHEMCAD-validated case");
  await run(page);
  await page.goto("./#/results/plant");
  await expect(picture(page)).toBeVisible({ timeout: 60_000 });
  const plain = await picture(page).screenshot();
  await page.getByRole("combobox", { name: "Colour" }).selectOption({ label: "Temperature" });
  const scale = page.getByRole("figure", { name: "Scale of the colours, Temperature" });
  await expect(scale).toContainText("[K]");
  expect((await scale.locator("div.num span").allInnerTexts()).map((x) => Number(x.replaceAll(",", "")))).toHaveLength(3);
  await expect.poll(async () => (await picture(page).screenshot()).equals(plain)).toBe(false);
  // Marks that stand still where less movement is asked for, and move elsewhere.
  await page.getByRole("button", { name: "Flow", exact: true }).click();
  await page.waitForTimeout(500);
  const still = await picture(page).screenshot();
  await page.waitForTimeout(500);
  expect((await picture(page).screenshot()).equals(still)).toBe(true);
  await page.getByRole("button", { name: "Flow", exact: true }).click();
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await page.getByRole("button", { name: "Flow", exact: true }).click();
  const moving = await picture(page).screenshot();
  await expect.poll(async () => (await picture(page).screenshot()).equals(moving)).toBe(false);
  expect(errors).toEqual([]);
});

test("the plant is exported with its mark, and two arrangements stand side by side (T1549, T1550)", async ({ page }) => {
  const errors = watchErrors(page);
  await page.goto("./");
  await openExample(page, "HDA benzene plant — CHEMCAD-validated case");
  await page.goto("./#/results/plant");
  await expect(picture(page)).toBeVisible({ timeout: 120_000 });
  const closed = await picture(page).screenshot();
  await page.getByRole("combobox", { name: "Shells" }).selectOption({ label: "Cut open" });
  await expect.poll(async () => (await picture(page).screenshot()).equals(closed)).toBe(false);
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export glTF" }).click();
  const file = await readFile(await (await download).path());
  expect((await download).suggestedFilename()).toMatch(/-concept\.glb$/);
  expect(file.subarray(0, 4).toString()).toBe("glTF");
  const json = JSON.parse(file.subarray(20, 20 + file.readUInt32LE(12)).toString());
  expect(json.scenes[0].extras.mark).toBe("Concept, not for construction");
  expect(json.images).toHaveLength(1); // the sign on the ground
  await page.getByRole("button", { name: "Compare arrangements" }).click();
  await expect(picture(page)).toHaveCount(2);
  await expect(page.getByText(/^Automatic, ground \d+ × \d+ m$/)).toBeVisible();
  expect(errors).toEqual([]);
});
