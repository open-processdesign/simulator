import { AxeBuilder } from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { openExample, run } from "./app";

/** Rules of WCAG 2.2, levels A and AA, that a program can check (T1022). */
const RULES = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

/** What is wrong on the page as it is now, one line per element. */
async function problems(page: Page, where: string): Promise<string[]> {
  const { violations } = await new AxeBuilder({ page }).withTags(RULES).analyze();
  return violations.flatMap((v) => v.nodes.map((n) => `${where}: ${v.id} ${n.target.join(" ")} ${n.any[0]?.message ?? ""}`));
}

test("the views have no accessibility error a program can find", async ({ page }) => {
  await page.goto("./");
  await page.getByRole("button", { name: "File", exact: true }).click();
  const found = await problems(page, "file menu");
  await page.keyboard.press("Escape");
  await openExample(page, "Benzene-toluene flash drum");
  await run(page);
  await page.locator(".react-flow__node").nth(1).click();
  found.push(...await problems(page, "flowsheet"));
  await page.locator(".react-flow__node").nth(1).dblclick();
  await expect(page.locator(".settings-window")).toBeVisible();
  found.push(...await problems(page, "settings"));
  await page.keyboard.press("Escape");
  for (const view of ["components", "thermo", "results/summary", "results/streams", "results/trace"]) {
    await page.goto(`./#/${view}`);
    await expect(page.locator("main").getByRole("heading").first()).toBeVisible();
    found.push(...await problems(page, view));
  }
  for (const event of ["opd:open-feeds", "opd:open-report"]) {
    await page.evaluate((name) => window.dispatchEvent(new Event(name)), event);
    await expect(page.locator("dialog[open]")).toBeVisible();
    found.push(...await problems(page, event));
    await page.keyboard.press("Escape");
  }
  expect(found).toEqual([]);
});

for (const half of [0, 1]) test(`the analysis tools have no accessibility error a program can find (${half + 1} of 2)`, async ({ page }) => {
  await page.goto("./#/analysis");
  const tools = page.locator("main nav button");
  await expect(tools.first()).toBeVisible();
  const found: string[] = [];
  for (let k = half; k < await tools.count(); k += 2) {
    await tools.nth(k).click();
    const { violations } = await new AxeBuilder({ page }).include("main").exclude("main nav").withTags(RULES).analyze();
    const name = await tools.nth(k).innerText();
    found.push(...violations.flatMap((v) => v.nodes.map((n) => `${name}: ${v.id} ${n.target.join(" ")} ${n.any[0]?.message ?? ""}`)));
  }
  expect(found).toEqual([]);
});

test("the keyboard reaches the drawing and moves between the process tabs", async ({ page }) => {
  await page.goto("./");
  await openExample(page, "Benzene-toluene flash drum");
  const tab = page.getByRole("tab", { name: /flash drum/ });
  await tab.focus();
  await page.keyboard.press("Tab");
  const outline = await page.evaluate(() => getComputedStyle(document.activeElement!).outlineStyle);
  expect(outline, "the focused control is marked").not.toBe("none");
  // A unit can be chosen with the keyboard; its properties then open.
  await page.locator(".react-flow__node").nth(1).focus();
  await page.keyboard.press("Enter");
  await expect(page.locator("[data-inspector]")).toHaveAttribute("aria-label", /F-101/);
  await page.keyboard.press("Enter");
  await expect(page.locator(".settings-window")).toBeVisible();
});
