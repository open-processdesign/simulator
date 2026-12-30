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
  await expect(page.getByTestId("run-state")).not.toHaveText("Current");
  await run(page);
});

test("opens the settings of a new unit on its first missing input", async ({ page }) => {
  await page.goto("./");
  const skip = page.getByRole("button", { name: "Skip", exact: true });
  if (await skip.isVisible()) await skip.click();
  await page.getByRole("complementary", { name: "Units", exact: true }).getByRole("button", { name: "Flash", exact: true }).click();
  await page.getByRole("tab", { name: "Simulation", exact: true }).click();
  await page.getByRole("button", { name: "Check Inputs", exact: true }).click();
  await page.getByRole("listitem").filter({ hasText: /Pressure \/ Pressure drop is missing/i })
    .getByRole("button", { name: /^Show F-/ }).click();
  const settings = page.getByRole("dialog", { name: /^Settings of/ });
  await expect(settings.getByRole("tab", { name: "Inputs" })).toHaveAttribute("aria-selected", "true");
  await expect(settings.locator('input[data-field="pressure"]')).toBeFocused();
  await expect(settings.getByRole("textbox", { name: "Duty", exact: true })).toBeVisible();
  await expect(settings.getByRole("textbox", { name: "Temperature", exact: true })).toBeVisible();
  await expect(settings.getByRole("region", { name: "Connections" })).toBeVisible();
});

test("a result opens the step that gave it, by keyboard and on a phone", async ({ page }) => {
  const errors = watchErrors(page);
  await page.goto("./");
  await openExample(page, "Benzene-toluene flash drum");
  await run(page);
  await page.goto("./#/results/streams");
  const density = await streamRow(page, "Density");

  await page.getByRole("button", { name: "How it was calculated: Density" }).focus();
  await page.keyboard.press("Enter");
  const window = page.getByRole("dialog", { name: "How it was calculated: Density" });
  await window.getByLabel("Stream").selectOption("S2");
  const shown = await window.locator("dt", { hasText: /^Density ρ$/ }).locator("xpath=following-sibling::dd[1]").innerText();
  expect(Number(shown.replaceAll(",", ""))).toBe(density[1]);
  await page.keyboard.press("Escape");
  await expect(window).toBeHidden();
  await expect(page.getByRole("button", { name: "How it was calculated: Density" })).toBeFocused();

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("./#/results/units");
  await page.getByRole("button", { name: /^How it was calculated: .*[Dd]uty/ }).first().click();
  const step = page.getByRole("dialog");
  await expect(step).toContainText(/Step \d+ of \d+ · F-101/);
  // Limits, other ways and the published cases of the unit (T1411).
  await step.getByText("Range of use, other ways and evidence").first().click();
  const cases = step.locator("section").filter({ has: page.getByRole("heading", { name: "Published cases" }) });
  await expect(cases).toContainText("F-101", { timeout: 60_000 });
  const box = (await step.boundingBox())!;
  expect(box.x).toBeGreaterThanOrEqual(0);
  expect(box.x + box.width).toBeLessThanOrEqual(390);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await step.getByRole("button", { name: "Close" }).click();
  await expect(step).toBeHidden();
  expect(errors).toEqual([]);
});

test("previews a single heater and blocks full reports until a full rerun", async ({ page }) => {
  const errors = watchErrors(page);
  await page.goto("./");
  await openExample(page, "Benzene–toluene shortcut column");
  await run(page);
  await page.goto("./#/flowsheet");
  await page.locator('.react-flow__node[data-id="H-1"]').click();
  await page.getByRole("tab", { name: "Simulation", exact: true }).click();
  await page.getByRole("button", { name: "Run selected", exact: true }).click();
  const preview = page.getByRole("dialog", { name: "Run selected" });
  await expect(preview).toContainText("S2 → H-1 → S3");
  await preview.getByRole("button", { name: "Run selected" }).click();
  await expect(page.getByText(/Recalculated H-1 and S3 only/).first()).toBeVisible();
  await page.getByRole("tab", { name: "Home", exact: true }).click();
  await expect(page.getByRole("toolbar", { name: "Commands" }).getByRole("button", { name: "Report", exact: true })).toHaveAttribute("aria-disabled", "true");
  await run(page);
  expect(errors).toEqual([]);
});


test("previews and runs a shortcut column with both outlets", async ({ page }) => {
  const errors = watchErrors(page);
  await page.goto("./");
  await openExample(page, "Benzene–toluene shortcut column");
  await run(page);
  await page.goto("./#/flowsheet");
  await page.locator('.react-flow__node[data-id="T-1"]').click();
  await page.getByRole("tab", { name: "Simulation", exact: true }).click();
  await page.getByRole("button", { name: "Run selected", exact: true }).click();
  const preview = page.getByRole("dialog", { name: "Run selected" });
  await expect(preview).toContainText(/S3.*T-1.*S4, S5/);
  await preview.getByRole("button", { name: "Run selected" }).click();
  await expect(page.getByText(/Recalculated T-1 and S4, S5 only/).first()).toBeVisible();
  await page.getByRole("tab", { name: "Home", exact: true }).click();
  await expect(page.getByRole("toolbar", { name: "Commands" }).getByRole("button", { name: "Report", exact: true })).toHaveAttribute("aria-disabled", "true");
  expect(errors).toEqual([]);
});

test("previews group and directional scopes before executing", async ({ page }) => {
  const errors = watchErrors(page);
  await page.goto("./");
  await openExample(page, "Benzene–toluene shortcut column");
  await run(page);
  await page.goto("./#/flowsheet");
  const ribbon = page.getByRole("toolbar", { name: "Commands" });
  await page.locator('.react-flow__node[data-id="H-1"]').click();
  await page.getByRole("tab", { name: "Simulation", exact: true }).click();
  await page.locator('.react-flow__node[data-id="P-1"]').click({ modifiers: ["Control"] });
  await ribbon.getByRole("button", { name: "Run group", exact: true }).click();
  const group = page.getByRole("dialog", { name: "Run group", exact: true });
  await expect(group).toContainText("S1 → P-1 → H-1 → S3");
  await group.getByRole("button", { name: "Close" }).click();
  await page.locator('.react-flow__node[data-id="H-1"]').click();
  for (const [name, order] of [
    ["Run downstream", "S2 → H-1 → T-1 → S4, S5"],
    ["Run upstream", "S1 → P-1 → H-1 → S3"],
  ]) {
    await ribbon.getByRole("button", { name, exact: true }).click();
    const preview = page.getByRole("dialog", { name, exact: true });
    await expect(preview).toContainText(order);
    await expect(preview.getByText(name === "Run upstream" ? "(Current input)" : "(Last full run)")).toBeVisible();
    if (name === "Run upstream") {
      await preview.getByRole("button", { name, exact: true }).click();
    } else {
      await preview.getByRole("button", { name: "Close" }).click();
    }
    await expect(preview).toBeHidden();
  }
  await expect(page.getByText(/Recalculated P-1, H-1 and S2, S3 only/).first()).toBeVisible();
  await page.getByRole("tab", { name: "Home", exact: true }).click();
  await expect(ribbon.getByRole("button", { name: "Report", exact: true })).toHaveAttribute("aria-disabled", "true");
  expect(errors).toEqual([]);
});
