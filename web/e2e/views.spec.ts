import { expect, test } from "@playwright/test";
import { LANGUAGES } from "../src/i18n/languages";
import { isRtl, scriptOf } from "../src/i18n/scripts";
import { chooseLanguage, openExample, savedFile, watchErrors } from "./app";
import en from "../locales/en.json" with { type: "json" };
import tr from "../locales/tr.json" with { type: "json" };

const VIEWS = ["flowsheet", "components", "thermo", "results", "analysis"];

test.describe("Analysis texts (T1576)", () => {
  test.use({ serviceWorkers: "block" });

  test("waits for the tool's texts on a direct link and on a language change", async ({ page }) => {
    let releaseEnglish!: () => void;
    let releaseTurkish!: () => void;
    const english = new Promise<void>((resolve) => { releaseEnglish = resolve; });
    const turkish = new Promise<void>((resolve) => { releaseTurkish = resolve; });
    await page.route(/\/assets\/analysis-(en|tr)-[^/]+\.json$/, async (route) => {
      await (route.request().url().includes("analysis-en-") ? english : turkish);
      await route.continue();
    });
    const main = page.locator("main");
    try {
      const requested = page.waitForRequest(/\/assets\/analysis-en-.*\.json$/);
      await page.goto("./#/analysis/vessel");
      await requested;
      await expect(main.getByRole("status")).toHaveText(en.run.opening);
      await expect(main.getByRole("heading", { level: 1 })).toHaveCount(0);
      releaseEnglish();
      await expect(main.getByText(en.analysis.vessel.intro)).toBeVisible();

      await chooseLanguage(page, "tr");
      await expect(main.getByRole("status")).toHaveText(tr.run.opening);
      await expect(main).not.toContainText("analysis.vessel.intro");
      releaseTurkish();
      await expect(main.getByText(tr.analysis.vessel.intro)).toBeVisible();
    } finally {
      releaseEnglish();
      releaseTurkish();
    }
  });
});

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
  test.setTimeout(30_000 * LANGUAGES.length);
  await page.goto("./");
  const files: unknown[] = [], results: string[] = [];
  for (const language of LANGUAGES) {
    await openExample(page, "Benzene-toluene flash drum");
    await chooseLanguage(page, language);
    await page.locator('[data-tour="run"]').first().click({ timeout: 120_000 });
    await expect(page.getByTestId("run-state").locator("xpath=preceding-sibling::span")).toHaveClass(/bg-ok/, { timeout: 120_000 });
    await chooseLanguage(page, "en");
    files.push(await savedFile(page));
    // A file is saved without its results, so they are read from the table.
    await page.goto("./#/results/streams");
    results.push(await page.getByRole("table", { name: "Stream table" }).first().innerText());
  }
  expect(results[0]).toMatch(/\d/);
  for (const table of results) expect(table).toBe(results[0]);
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

test("other scripts load their font for the page and for print; other languages load none (T1444, T1449)", async ({ page }) => {
  const errors = watchErrors(page), fonts: string[] = [];
  page.on("request", (r) => { if (/noto-sans/.test(r.url()) && r.resourceType() === "font") fonts.push(r.url()); });
  // The page that is printed says what it holds instead of opening the dialog.
  await page.addInitScript(() => {
    window.print = () => {
      const { documentElement: html, fonts: own } = document;
      (window.top as unknown as { printed: object }).printed = { dir: html.dir, lang: html.lang, fonts: [...own].filter((f) => f.status === "loaded").map((f) => f.family.replace(/"/g, "")) };
    };
  });
  await page.goto("./");
  await openExample(page, "Benzene-toluene flash drum");
  await page.locator('[data-tour="run"]').first().click({ timeout: 120_000 });
  await expect(page.getByTestId("run-state").locator("xpath=preceding-sibling::span")).toHaveClass(/bg-ok/, { timeout: 120_000 });
  await chooseLanguage(page, "de");
  await page.goto("./#/results");
  expect(fonts).toEqual([]);
  for (const language of LANGUAGES.filter(scriptOf)) {
    const { family } = scriptOf(language)!;
    await chooseLanguage(page, language);
    await expect.poll(() => page.evaluate((name) => [...document.fonts].some((f) => f.family.replace(/"/g, "") === name && f.status === "loaded"), family), { message: `${language}: font on the page` }).toBe(true);
    await expect(page.locator("html")).toHaveAttribute("dir", isRtl(language) ? "rtl" : "ltr");
    // The command opens the report design; the PDF comes from its preview (T1571).
    await page.getByRole("button", { name: "PDF" }).first().click();
    const report = page.locator("main");
    await report.locator('button[data-format="preview"]').click();
    await report.locator('button[data-format="pdf"]:enabled').click();
    await expect.poll(() => page.evaluate(() => (window as unknown as { printed?: { lang: string } }).printed?.lang)).toBe(language);
    const printed = await page.evaluate(() => (window as unknown as { printed: { dir: string; fonts: string[] } }).printed);
    expect(printed.fonts, `${language}: font in print`).toContain(family);
    expect(printed.dir).toBe(isRtl(language) ? "rtl" : "ltr");
  }
  expect(errors).toEqual([]);
});

test("Arabic goes from right to left; the flowsheet, formulas and numbers do not (T1449)", async ({ page }) => {
  await page.goto("./");
  await openExample(page, "Benzene-toluene flash drum");
  await page.goto("./#/flowsheet");
  const places = () => page.locator(".react-flow__node").evaluateAll((nodes) => nodes.map((n) => (n as HTMLElement).style.transform));
  const steps = async () => (await page.locator('[data-tour="components"]:visible').first().boundingBox())!.x;
  const before = await places();
  expect(await steps()).toBeLessThan(720);
  await chooseLanguage(page, "ar");
  expect(await places()).toEqual(before);
  expect(await page.locator(".react-flow").first().evaluate((e) => getComputedStyle(e).direction)).toBe("ltr");
  // The steps stand on the other side of the window.
  expect(await steps()).toBeGreaterThan(720);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(1440);
  const num = page.locator(".num").first();
  if (await num.count()) expect(await num.evaluate((e) => getComputedStyle(e).direction)).toBe("ltr");
});
