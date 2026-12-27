import { readFile } from "node:fs/promises";
import { expect, test, type Page } from "@playwright/test";
import { run, streamRow, watchErrors } from "./app";

const q = (value: number, unit: string) => ({ value, unit });
/** A feed of three alkanes; the comparison takes it from here. */
const FEED = JSON.stringify({
  format: "opd-flowsheet", version: "0.1", name: "Alkanes", thermo: { package: "PR" },
  components: [{ id: "pentane", name: "pentane", cas: "109-66-0" }, { id: "hexane", name: "hexane", cas: "110-54-3" }, { id: "heptane", name: "heptane", cas: "142-82-5" }],
  units: [{ id: "FEED-1", type: "feed" }, { id: "PROD-1", type: "product" }],
  streams: [{ id: "S1", from: { unit: "FEED-1", port: "out" }, to: { unit: "PROD-1", port: "in" },
    state: { vapor_fraction: q(0, "1"), pressure: q(2e5, "Pa"), molar_flow: q(100, "mol/s"), mole_fractions: { pentane: 0.4, hexane: 0.3, heptane: 0.3 } } }],
  layout: { "FEED-1": { x: 0, y: 0 }, "PROD-1": { x: 200, y: 0 } },
});

async function openFile(page: Page, text: string) {
  await page.goto("./");
  const skip = page.getByRole("button", { name: /^(Skip|Atla)$/ });
  if (await skip.isVisible()) await skip.click();
  await page.locator('input[type="file"][accept*="json"]').first().setInputFiles({ name: "feed.opd.json", mimeType: "application/json", buffer: Buffer.from(text) });
}

async function compare(page: Page, tool: string, button: string) {
  await page.goto("./#/analysis");
  const phone = page.locator("main select").first(), list = page.locator("main nav").getByRole("button", { name: tool, exact: true });
  await expect(phone.or(list).first()).toBeVisible();
  if (await list.count()) await list.click();
  else await phone.selectOption({ label: tool });
  await page.getByRole("button", { name: button, exact: true }).click({ timeout: 120_000 });
  await expect(page.getByRole("article")).toHaveCount(2, { timeout: 120_000 });
}

test("every sequence opens as a flowsheet, and its file gives the same numbers in another browser", async ({ page }) => {
  const errors = watchErrors(page);
  await openFile(page, FEED);
  for (const structure of ["A/BC, B/C", "AB/C, A/B"]) {
    await page.getByRole("tab", { name: "Alkanes" }).click();
    await compare(page, "Distillation sequences", "Compare");
    const card = page.getByRole("article", { name: structure });
    await expect(card.getByText("kept", { exact: true })).toBeVisible({ timeout: 120_000 }); // the screening has judged it
    await expect(card.getByText("not calculated")).toHaveCount(2); // the rigorous solution and the cost are not connected yet
    await card.getByRole("button", { name: "Open as flowsheet" }).click();
    await expect(page.getByRole("tab", { name: `Sequence ${structure}` })).toHaveAttribute("aria-selected", "true");
    await run(page);
    await page.goto("./#/results/streams");
    const flows = await streamRow(page, "Molar flow"), pentane = await streamRow(page, "x pentane");
    expect(flows).toHaveLength(5); // feed, one stream between the columns, three products
    expect(Math.max(...pentane)).toBeGreaterThan(0.95);

    const download = page.waitForEvent("download");
    await page.getByRole("button", { name: "Save as file" }).click();
    const saved = await readFile(await (await download).path(), "utf8");
    const other = await page.context().browser()!.newContext({ baseURL: "http://localhost:4173/", viewport: { width: 1440, height: 900 }, locale: "en-US" });
    const second = await other.newPage();
    await openFile(second, saved);
    await run(second);
    await second.goto("./#/results/streams");
    expect(await streamRow(second, "Molar flow")).toEqual(flows);
    expect(await streamRow(second, "x pentane")).toEqual(pentane);
    await other.close();
  }
  expect(errors).toEqual([]);
});

test("the comparison fits a phone, in Turkish", async ({ page }) => {
  const errors = watchErrors(page);
  await page.addInitScript(() => localStorage.setItem("opd.language", "tr"));
  await page.setViewportSize({ width: 390, height: 844 });
  await openFile(page, FEED);
  await expect(page.locator("html")).toHaveAttribute("lang", "tr");
  await compare(page, "Damıtma dizileri", "Karşılaştır");
  const main = page.locator("main");
  await expect(main.getByText("geçti", { exact: true }).first()).toBeVisible({ timeout: 120_000 });
  expect(await main.innerText()).not.toMatch(/\b[a-z_]+\.[a-z_]+\.[a-z_]+\b/);
  const tooWide = await main.evaluate((node) => [...node.querySelectorAll("article, form, section, svg, button")].filter((e) => e.getBoundingClientRect().right > 390.5).map((e) => e.outerHTML.slice(0, 120)));
  expect(tooWide).toEqual([]);
  await page.getByRole("article").first().getByRole("button", { name: "Akış şeması olarak aç" }).click();
  await expect(page.locator(".react-flow__node")).toHaveCount(6);
  expect(errors).toEqual([]);
});
