import { expect, test } from "@playwright/test";
import { openExample, run, watchErrors } from "./app";

test("advice on a solved example is calculated and opened as a flowsheet (T1430)", async ({ page }) => {
  const errors = watchErrors(page);
  await page.goto("./");
  await openExample(page, "Benzene–toluene shortcut column");
  await run(page);
  await page.goto("./#/results/advice");
  const waiting = page.getByRole("list", { name: "Not calculated yet" });
  await expect(waiting.getByRole("article")).toHaveCount(2, { timeout: 60_000 });
  await waiting.getByRole("article", { name: /^Heat H-1 with the hot stream/ }).getByRole("button", { name: "Calculate" }).click();
  const done = page.getByRole("list", { name: "Calculated", exact: true }).getByRole("article");
  await expect(done).toContainText("Costs less", { timeout: 60_000 });

  await page.setViewportSize({ width: 390, height: 844 });
  for (const line of await page.locator("main details > summary").all()) await line.click();
  expect(await page.evaluate(() => document.documentElement.scrollWidth), "wider than the phone").toBeLessThanOrEqual(390);
  await page.setViewportSize({ width: 1280, height: 800 });

  await page.getByRole("combobox").filter({ has: page.getByRole("option", { name: "Türkçe" }) }).selectOption({ label: "Türkçe" });
  await expect(page.locator("html")).toHaveAttribute("lang", "tr");
  // A missing translation would show its key.
  expect(await page.locator("main").innerText()).not.toMatch(/\b(advice|analysis|results)\.[a-z_]+\.[a-z_]+\b|{{/);

  await page.getByRole("button", { name: "Değiştirilmiş akış şemasını aç" }).click();
  await expect(page.locator("[role=tab][aria-controls=process-editor]")).toHaveCount(2);
  expect(errors).toEqual([]);
});
