import { expect, test, type Page } from "@playwright/test";
import { spawnSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { openExample, run, savedFile, watchErrors } from "./app";

/** Release checks of the ribbon that no other browser test covers (T1574): V09 widths and zoom, V11 old file and two documents, V12 one measured pass. */

/** A file as the first version wrote it: no layout, no names, no options, no results. */
const old = {
  format: "opd-flowsheet", version: "0.1", name: "Old heater",
  components: [{ id: "water", name: "water", cas: "7732-18-5" }],
  thermo: { package: "IAPWS97" },
  units: [{ id: "FEED-1", type: "feed" }, { id: "OLD-H", type: "heater", specs: { temperature: { value: 350, unit: "K" } } }, { id: "PROD-1", type: "product" }],
  streams: [
    { id: "S1", from: { unit: "FEED-1", port: "out" }, to: { unit: "OLD-H", port: "in" },
      state: { temperature: { value: 300, unit: "K" }, pressure: { value: 200000, unit: "Pa" }, molar_flow: { value: 10, unit: "mol/s" }, mole_fractions: { water: 1 } } },
    { id: "S2", from: { unit: "OLD-H", port: "out" }, to: { unit: "PROD-1", port: "in" } },
  ],
};

const overflow = (page: Page) => page.evaluate(() => {
  const root = document.scrollingElement!;
  return root.scrollWidth - root.clientWidth;
});

// 125 % and 200 % zoom of a 1440 × 900 window leave 1152 × 720 and 720 × 450 CSS pixels.
const SIZES = [
  ["1920 px", 1920, 1080], ["1366 px", 1366, 768], ["1080 px", 1080, 800], ["1079 px", 1079, 800], ["768 px", 768, 1024],
  ["phone, landscape", 844, 390], ["zoom 125 %", 1152, 720], ["zoom 200 %", 720, 450],
] as const;

test("a solved case at every release width and zoom (V09)", async ({ page }, testInfo) => {
  const errors = watchErrors(page);
  await page.goto("./");
  await openExample(page, "Benzene–toluene shortcut column");
  await run(page);
  const found: Record<string, Record<string, number>> = {};
  for (const [name, width, height] of SIZES) {
    await page.setViewportSize({ width, height });
    found[name] = {};
    for (const view of ["results", "analysis", "flowsheet"]) {
      await page.goto(`./#/${view}`);
      await page.waitForTimeout(500);
      found[name][view] = await overflow(page);
    }
    await testInfo.attach(`flowsheet at ${name}`, { body: await page.screenshot(), contentType: "image/png" });
  }
  // Pixels by which the page scrolls sideways.
  console.log(`V09 ${JSON.stringify(found)}`);
  for (const [name] of SIZES) expect(found[name], name).toEqual({ results: 0, analysis: 0, flowsheet: 0 });
  expect(errors).toEqual([]);
});

test("an old file and a second document stay apart (V11)", async ({ page }) => {
  const errors = watchErrors(page);
  await page.addInitScript(() => { localStorage.setItem("opd.tour", "done"); localStorage.setItem("opd.language", "en"); });
  await page.goto("./");
  await page.getByRole("button", { name: "File", exact: true }).click();
  await page.locator('input[type="file"][accept*="json"]').first().setInputFiles({ name: "old.opd.json", mimeType: "application/json", buffer: Buffer.from(JSON.stringify(old)) });
  await page.goto("./#/flowsheet");
  await expect(page.locator('.react-flow__node[data-id="OLD-H"]')).toBeVisible();
  const before = await savedFile(page) as typeof old;
  // Everything that the old file said is still there.
  expect(before.units).toMatchObject(old.units);
  expect(before.streams).toMatchObject(old.streams);

  const tabs = page.getByRole("tablist", { name: "Process tabs" }).getByRole("tab");
  const count = await tabs.count();
  await page.getByRole("button", { name: "New process tab" }).click();
  await expect(tabs).toHaveCount(count + 1);
  await openExample(page, "Benzene–toluene shortcut column");
  await expect(page.locator('.react-flow__node[data-id="T-1"]')).toBeVisible();
  await expect(page.locator('.react-flow__node[data-id="OLD-H"]')).toHaveCount(0);

  await tabs.filter({ hasText: "Old heater" }).click();
  await expect(page.locator('.react-flow__node[data-id="OLD-H"]')).toBeVisible();
  await expect(page.locator('.react-flow__node[data-id="T-1"]')).toHaveCount(0);
  expect((await savedFile(page) as typeof old).units).toEqual(before.units);
  await run(page);
  expect(errors).toEqual([]);
});

test("measures one pass from calculation to results in one browser (V12)", async ({ page }) => {
  await page.goto("./");
  await openExample(page, "HDA benzene plant — CHEMCAD-validated case");
  const heap = () => page.evaluate(() =>
    (window.performance as Performance & { memory?: { usedJSHeapSize: number } }).memory?.usedJSHeapSize ?? null);
  const timed = async <T,>(name: string, step: () => Promise<T>) => {
    const heapBefore = await heap();
    const start = performance.now();
    const result = await step();
    const elapsedMs = Math.round(performance.now() - start);
    console.log(`V12 ${JSON.stringify({ name, elapsedMs, heapBefore, heapAfter: await heap() })}`);
    return result;
  };
  await timed("first run with engine start", () => run(page));
  await timed("results page", async () => {
    await page.goto("./#/results/streams");
    await expect(page.getByRole("main").getByRole("table", { name: "Stream table" })).toBeVisible();
  });
  const streams = page.getByRole("main").getByRole("table", { name: "Stream table" });
  const displayed = await streams.evaluate(table => ({
    streams: Array.from(table.querySelectorAll("thead th button"), button => button.textContent!.trim()),
    rows: Array.from(table.querySelectorAll("tbody tr")).slice(1).map(row => [
      row.querySelector("th")!.getAttribute("aria-label"),
      ...Array.from(row.querySelectorAll("td"), cell => cell.textContent!.trim()),
    ]),
  }));
  await timed("analysis page", async () => {
    await page.goto("./#/analysis");
    await expect(page.locator("main").getByRole("heading").first()).toBeVisible();
  });
  await page.goto("./#/flowsheet");
  await timed("saved file", () => savedFile(page));

  const ribbon = page.getByRole("toolbar", { name: "Commands" });
  const hostWorkbook = await timed("Excel workbook", async () => {
    const download = page.waitForEvent("download");
    await ribbon.getByRole("button", { name: "Excel", exact: true }).click();
    return (await download).path();
  });
  const python = process.env.OPD_WORKBOOK_PYTHON ?? "python"; // needs openpyxl
  const reader = fileURLToPath(new URL("../src/results/read_workbook.py", import.meta.url));
  const verification = spawnSync(python, [reader, hostWorkbook], { input: JSON.stringify(displayed), encoding: "utf8" });
  expect(verification.status, verification.error?.message ?? verification.stderr + verification.stdout).toBe(0);
  console.log(verification.stdout.trim());

  await page.goto("./#/results/tables");
  await timed("chart", async () => {
    await page.getByRole("main").getByRole("button", { name: "Create chart", exact: true }).click();
    const chart = page.getByRole("dialog", { name: "Create chart" });
    await chart.getByRole("textbox", { name: "Chart name" }).fill("Release stream chart");
    await chart.getByRole("button", { name: "Pin this run", exact: true }).click();
    await chart.getByRole("button", { name: "Add to report", exact: true }).click();
    const download = page.waitForEvent("download");
    await chart.getByRole("button", { name: "SVG", exact: true }).click();
    expect(readFileSync(await (await download).path(), "utf8")).toContain("Release stream chart");
    await chart.getByRole("button", { name: "Close", exact: true }).click();
  });
  await timed("design report", async () => {
    await page.getByRole("tab", { name: "Reports", exact: true }).click();
    await ribbon.getByRole("button", { name: "Engineering design report", exact: true }).click();
    const report = page.getByRole("region", { name: "Preview" });
    await report.getByRole("button", { name: "Preview", exact: true }).click();
    await expect(report.locator("iframe").contentFrame().getByRole("heading", { name: "Release stream chart" })).toBeVisible();
    const download = page.waitForEvent("download");
    await report.getByRole("button", { name: "Report (Word)", exact: true }).click();
    const file = await download;
    expect(file.suggestedFilename()).toMatch(/-design-report\.docx$/);
    expect(readFileSync(await file.path()).includes(Buffer.from("word/document.xml"))).toBe(true);
  });
});
