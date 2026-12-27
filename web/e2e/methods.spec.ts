import { expect, test, type Page } from "@playwright/test";
import { watchErrors } from "./app";

const MIXTURE = JSON.stringify({
  format: "opd-flowsheet", version: "0.1", name: "Butanol", thermo: { package: "PR" },
  components: [{ id: "butanol", name: "1-butanol", cas: "71-36-3" }, { id: "water", name: "water", cas: "7732-18-5" }], units: [], streams: [],
});

async function open(page: Page) {
  await page.goto("./");
  const skip = page.getByRole("button", { name: /^(Skip|Atla)$/ });
  if (await skip.isVisible()) await skip.click();
  await page.locator('input[type="file"][accept*="json"]').first().setInputFiles({ name: "mixture.opd.json", mimeType: "application/json", buffer: Buffer.from(MIXTURE) });
  await page.goto("./#/thermo");
}

test("the methods for a mixture stand side by side, and the choice can be undone", async ({ page }) => {
  const errors = watchErrors(page);
  await open(page);
  await page.getByRole("button", { name: "Compare methods", exact: true }).click({ timeout: 120_000 });
  await expect(page.getByRole("status").filter({ hasText: /methods searched/ })).toContainText(/[5-9] of/, { timeout: 120_000 });
  await page.getByRole("button", { name: "Stop", exact: true }).click();
  const remains = page.getByRole("table", { name: "Methods that remain" });
  await expect(remains).toBeVisible({ timeout: 90_000 });
  await expect(page.getByText(/two liquids when it boils/).first()).toBeVisible();
  await page.getByText(/^Left out \(/).click();
  await expect(page.getByRole("table", { name: /^Left out/ }).getByRole("row", { name: /Wilson/ })).toContainText("Cannot give a second liquid");
  expect(await page.locator("main").innerText()).not.toMatch(/\bmethod_search\./);
  await expect(page.getByRole("radio", { name: /^Peng–Robinson/ })).toBeChecked();
  await remains.getByRole("button", { name: "Use NRTL" }).click();
  await expect(page.getByRole("radio", { name: /^NRTL/ })).toBeChecked();
  await page.getByRole("button", { name: /^Undo/ }).first().click();
  await expect(page.getByRole("radio", { name: /^Peng–Robinson/ })).toBeChecked();
  await test.info().attach("methods", { body: await page.screenshot({ fullPage: true }), contentType: "image/png" });
  expect(errors).toEqual([]);
});

test("they fit a phone, in Turkish", async ({ page }) => {
  const errors = watchErrors(page);
  await page.addInitScript(() => localStorage.setItem("opd.language", "tr"));
  await page.setViewportSize({ width: 390, height: 844 });
  await open(page);
  await page.getByRole("button", { name: "Yöntemleri karşılaştır", exact: true }).click({ timeout: 120_000 });
  await expect(page.getByRole("status").filter({ hasText: /tanesi arandı/ })).toContainText(/yöntemden [4-9]/, { timeout: 120_000 });
  await page.getByRole("button", { name: "Durdur", exact: true }).click();
  await expect(page.getByRole("table", { name: "Kalan yöntemler" })).toBeVisible({ timeout: 90_000 });
  await page.getByText(/^Elenenler \(/).click();
  const main = page.locator("main");
  expect(await main.innerText()).not.toMatch(/\b[a-z_]+\.[a-z_]+\.[a-z_]+\b/);
  // The row of headers is for screen readers only here: every cell shows its own name instead.
  const tooWide = await main.evaluate((node) => [...node.querySelectorAll("section, table, td, th, button, li")].filter((e) => !e.closest("thead.sr-only")).filter((e) => e.getBoundingClientRect().right > 390.5).map((e) => e.outerHTML.slice(0, 120)));
  expect(tooWide).toEqual([]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  expect(errors).toEqual([]);
});
