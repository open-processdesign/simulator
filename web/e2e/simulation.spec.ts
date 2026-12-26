import { readFile } from "node:fs/promises";
import { expect, test } from "@playwright/test";
import { openExample, run, streamRow, watchErrors } from "./app";

test("solves a column, closes the balance, and saves and reopens it", async ({ page }) => {
  const errors = watchErrors(page);
  await page.goto("./");
  await openExample(page, "Benzene–toluene shortcut column");
  await run(page);
  await page.goto("./#/results/streams");

  const flows = await streamRow(page, "Molar flow");
  const benzene = await streamRow(page, "x benzene");
  expect(flows).toHaveLength(5);
  // Feed S1 = distillate S4 + bottoms S5, in total and for benzene, to the digits shown.
  expect(flows[3] + flows[4]).toBeCloseTo(flows[0], 3);
  expect(flows[3] * benzene[3] + flows[4] * benzene[4]).toBeCloseTo(flows[0] * benzene[0], 1);
  expect(benzene[3]).toBeGreaterThan(benzene[0]);

  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Save as file" }).click();
  const path = await (await download).path();
  const saved = JSON.parse(await readFile(path, "utf8"));
  expect(saved.format).toBeTruthy();
  expect(saved.units).toHaveLength(6);

  // A file from disk opens in a new visitor's browser and gives the same numbers.
  const other = await page.context().browser()!.newContext({ baseURL: "http://localhost:4173/", viewport: { width: 1440, height: 900 }, locale: "en-US" });
  const second = await other.newPage();
  await second.goto("./");
  await second.getByRole("button", { name: "File", exact: true }).click();
  await second.locator('input[type="file"][accept*="json"]').first().setInputFiles({ name: "column.opd.json", mimeType: "application/json", buffer: Buffer.from(JSON.stringify(saved)) });
  await run(second);
  await second.goto("./#/results/streams");
  expect(await streamRow(second, "Molar flow")).toEqual(flows);
  await other.close();
  expect(errors).toEqual([]);
});

test("solves a plant with recycles", async ({ page }) => {
  const errors = watchErrors(page);
  await page.goto("./");
  await openExample(page, "Toluene hydrodealkylation loop (simplified)");
  await run(page);
  await page.goto("./#/results/streams");
  const temperatures = await streamRow(page, "Temperature");
  expect(temperatures.length).toBeGreaterThan(5);
  expect(temperatures.every((value) => value > 200 && value < 1500)).toBe(true);
  expect(errors).toEqual([]);
});

test("runs again after an input changes, and says when results are old", async ({ page }) => {
  await page.goto("./");
  await openExample(page, "Benzene-toluene flash drum");
  await run(page);
  await page.goto("./#/thermo");
  await page.locator('input[name=thermo-package][value=SRK]').check();
  await expect(page.getByRole("contentinfo").getByText("Converged", { exact: true })).toBeHidden();
  await run(page);
});

test("opens the settings of a new unit on its first missing input", async ({ page }) => {
  await page.goto("./");
  const skip = page.getByRole("button", { name: "Skip", exact: true });
  if (await skip.isVisible()) await skip.click();
  await page.getByRole("complementary", { name: "Units", exact: true }).getByRole("button", { name: "Flash drum", exact: true }).click();
  await page.locator(".react-flow__node").first().dblclick();
  const settings = page.getByRole("dialog", { name: /^Settings of/ });
  await expect(settings.getByRole("tab", { name: "Inputs" })).toHaveAttribute("aria-selected", "true");
  await expect(settings.locator('input[data-field="pressure"]')).toBeFocused();
});
