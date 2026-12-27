import { expect, test } from "@playwright/test";
import { LANGUAGES } from "../src/i18n/languages";
import { chooseLanguage, openExample, savedFile, watchErrors } from "./app";

const VIEWS = ["flowsheet", "components", "thermo", "results", "analysis"];

for (const language of LANGUAGES) {
  test(`every view opens without an error (${language})`, async ({ page }) => {
    const errors = watchErrors(page);
    await page.goto("./");
    await openExample(page, "HDA benzene plant — CHEMCAD-validated case");
    await chooseLanguage(page, language);
    for (const view of VIEWS) {
      await page.goto(`./#/${view}`);
      await expect(page.locator("main").getByRole("heading").first()).toBeVisible();
      // A missing translation would show its key.
      expect(await page.locator("main").innerText()).not.toMatch(/\b[a-z_]+\.[a-z_]+\.[a-z_]+\b/);
    }
    expect(errors).toEqual([]);
  });
}

test("a flowsheet solved in any language gives the same file", async ({ page }) => {
  await page.goto("./");
  const files: unknown[] = [];
  for (const language of LANGUAGES) {
    await openExample(page, "Benzene-toluene flash drum");
    await chooseLanguage(page, language);
    await page.locator('[data-tour="run"]').first().click({ timeout: 120_000 });
    await expect(page.getByTestId("run-state").locator("xpath=preceding-sibling::span")).toHaveClass(/bg-ok/, { timeout: 120_000 });
    await chooseLanguage(page, "en");
    files.push(await savedFile(page));
  }
  expect((files[0] as { results: object }).results).toBeTruthy();
  for (const file of files) expect(file).toEqual(files[0]);
});

for (const language of LANGUAGES) test(`a phone shows the flowsheet and the main views (${language})`, async ({ page }) => {
  const errors = watchErrors(page);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.addInitScript((l) => window.localStorage.setItem("opd.language", l), language);
  await page.goto("./");
  await expect(page.locator("[data-phone=true]")).toBeVisible();
  await expect(page.locator("html")).toHaveAttribute("lang", language);
  for (const view of VIEWS) {
    await page.goto(`./#/${view}`);
    await expect(page.locator("main")).toBeVisible();
    const width = await page.evaluate(() => document.documentElement.scrollWidth);
    expect(width, `${view} is wider than the phone`).toBeLessThanOrEqual(390);
  }
  expect(errors).toEqual([]);
});
