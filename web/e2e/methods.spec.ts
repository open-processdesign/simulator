import { expect, test, type Page } from "@playwright/test";
import { openExample, watchErrors } from "./app";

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
  await expect(page.getByText(/^A method in this list is not proven right/)).toBeVisible();
  await expect(page.getByText(/azeotrope; whether a second liquid forms is open/).first()).toBeVisible();
  console.log("LIVE", page.url(), await page.getByText(/not proven right/).innerText(), "|", await remains.getByRole("row", { name: /Wilson/ }).innerText());
  await expect(remains.getByRole("row", { name: /Wilson/ })).toContainText("May miss a second liquid");
  await page.getByText(/^Left out \(/).click();
  await expect(page.getByRole("table", { name: /^Left out/ }).getByRole("row", { name: /Raoult/ })).toContainText("Cannot give the azeotrope");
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

test("a whole flowsheet with several methods: where they part, costs, what depends on them, measurements", async ({ page }) => {
  const errors = watchErrors(page);
  await page.goto("./");
  await openExample(page, "Methanol–water column (NRTL)");
  await page.goto("./#/analysis");
  await page.locator("main nav").getByRole("button", { name: "Model comparison", exact: true }).click();
  await page.locator("label", { hasText: /^Compare/ }).locator("select").selectOption({ label: "Whole flowsheet" });
  await page.getByRole("button", { name: "Compare", exact: true }).click({ timeout: 120_000 });
  const region = (name: string) => page.getByRole("region", { name, exact: true });
  await expect(region("Where the methods part").getByText(/^The two methods part at|^No unit differs/)).toBeVisible({ timeout: 120_000 });
  await expect(region("What the difference costs").getByRole("row", { name: /^Utilities/ })).toContainText(/\d{3},\d{3}/, { timeout: 60_000 });
  await expect(region("What depends on the method").getByText(/^Results that change with the method: \d+ of \d+/)).toBeVisible({ timeout: 60_000 });
  await expect(region("Compared with measurements").getByRole("article").first()).toContainText("Resa, Goenaga", { timeout: 60_000 });
  expect(await page.locator("main").innerText()).not.toMatch(/\bmethod_[a-z]+\.[a-z_]+/);
  const saved = page.waitForEvent("download");
  await page.getByRole("button", { name: "Report as Word", exact: true }).click();
  expect((await saved).suggestedFilename()).toMatch(/-methods\.docx$/);
  expect(errors).toEqual([]);
});
