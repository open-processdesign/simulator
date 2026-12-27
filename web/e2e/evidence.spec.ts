import { expect, test } from "@playwright/test";
import { openExample, run, watchErrors } from "./app";

test("the evidence of a solved example, in both languages and on a phone (T1404)", async ({ page }) => {
  const errors = watchErrors(page);
  await page.goto("./");
  await openExample(page, "HDA benzene plant — CHEMCAD-validated case");
  await run(page);
  await page.goto("./#/results/evidence");
  const list = page.getByRole("list", { name: "Evidence", exact: true });
  await expect(list.locator("details")).toHaveCount(5, { timeout: 60_000 });
  // The published case of this very flowsheet is found, and what no case covers is named.
  await expect(list).toContainText("This flowsheet is the case.");
  await expect(list).toContainText(/No evidence for \d+ of \d+|Every unit/);

  await page.setViewportSize({ width: 390, height: 844 });
  for (const line of await list.locator("summary").all()) await line.click();
  expect(await page.evaluate(() => document.documentElement.scrollWidth), "wider than the phone").toBeLessThanOrEqual(390);
  await page.setViewportSize({ width: 1280, height: 800 });

  await page.getByRole("combobox").filter({ has: page.getByRole("option", { name: "Türkçe" }) }).selectOption({ label: "Türkçe" });
  await expect(page.locator("html")).toHaveAttribute("lang", "tr");
  // A missing translation would show its key.
  expect(await page.locator("main").innerText()).not.toMatch(/\b(evidence|analysis|results)\.[a-z_]+\.[a-z_]+\b/);
  expect(errors).toEqual([]);
});
