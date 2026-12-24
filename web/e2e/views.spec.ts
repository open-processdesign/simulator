import { expect, test } from "@playwright/test";
import { openExample, watchErrors } from "./app";

const VIEWS = ["flowsheet", "components", "thermo", "results", "analysis"];

for (const [language, option] of [["en", "English"], ["tr", "Türkçe"]]) {
  test(`every view opens without an error (${language})`, async ({ page }) => {
    const errors = watchErrors(page);
    await page.goto("./");
    await openExample(page, "HDA benzene plant — CHEMCAD-validated case");
    await page.getByRole("combobox").filter({ has: page.getByRole("option", { name: "Türkçe" }) }).selectOption({ label: option });
    await expect(page.locator("html")).toHaveAttribute("lang", language);
    for (const view of VIEWS) {
      await page.goto(`./#/${view}`);
      await expect(page.locator("main").getByRole("heading").first()).toBeVisible();
      // A missing translation would show its key.
      expect(await page.locator("main").innerText()).not.toMatch(/\b[a-z_]+\.[a-z_]+\.[a-z_]+\b/);
    }
    expect(errors).toEqual([]);
  });
}

test("a phone shows the flowsheet and the main views", async ({ page }) => {
  const errors = watchErrors(page);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("./");
  await expect(page.locator("[data-phone=true]")).toBeVisible();
  for (const view of VIEWS) {
    await page.goto(`./#/${view}`);
    await expect(page.locator("main")).toBeVisible();
    const width = await page.evaluate(() => document.documentElement.scrollWidth);
    expect(width, `${view} is wider than the phone`).toBeLessThanOrEqual(390);
  }
  expect(errors).toEqual([]);
});
