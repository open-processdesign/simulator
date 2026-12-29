import { readFile } from "node:fs/promises";
import { expect, test, type Page } from "@playwright/test";
import { run, streamRow, watchErrors } from "./app";

const q = (value: number, unit: string) => ({ value, unit });
const CAS = { pentane: "109-66-0", hexane: "110-54-3", heptane: "142-82-5", octane: "111-65-9", nonane: "111-84-2", decane: "124-18-5" };
/** An alkane feed for the sequence tool. */
const feed = (...names: (keyof typeof CAS)[]) => JSON.stringify({
  format: "opd-flowsheet", version: "0.1", name: "Alkanes", thermo: { package: "PR" },
  components: names.map((name) => ({ id: name, name, cas: CAS[name] })),
  units: [{ id: "FEED-1", type: "feed" }, { id: "PROD-1", type: "product" }],
  streams: [{ id: "S1", from: { unit: "FEED-1", port: "out" }, to: { unit: "PROD-1", port: "in" },
    state: { vapor_fraction: q(0, "1"), pressure: q(2e5, "Pa"), molar_flow: q(100, "mol/s"), mole_fractions: Object.fromEntries(names.map((name, k) => [name, names.length === 3 ? (k ? 0.3 : 0.4) : 1 / names.length])) } }],
  layout: { "FEED-1": { x: 0, y: 0 }, "PROD-1": { x: 200, y: 0 } },
});

/** Its rigorous columns give up at once (wide boiling range), so the shortcut flowsheets are what opens. */
const QUICK = feed("pentane", "heptane", "nonane");

async function openFile(page: Page, text: string) {
  await page.goto("./");
  const skip = page.getByRole("button", { name: /^(Skip|Atla)$/ });
  if (await skip.isVisible()) await skip.click();
  await page.locator('input[type="file"][accept*="json"]').first().setInputFiles({ name: "feed.opd.json", mimeType: "application/json", buffer: Buffer.from(text) });
}

async function compare(page: Page, tool: string, button: string, targets?: string, expected = 2) {
  await page.goto("./#/analysis");
  const phone = page.locator("main select").first(), list = page.locator("main nav").getByRole("button", { name: tool, exact: true });
  await expect(phone.or(list).first()).toBeVisible();
  if (await list.count()) await list.click();
  else await phone.selectOption({ label: tool });
  if (targets) for (const cell of await page.getByRole("textbox", { name: /(Purity|Recovery)$/ }).all()) { await cell.fill(targets); await cell.press("Tab"); }
  await page.getByRole("button", { name: button, exact: true }).click({ timeout: 120_000 });
  await expect(page.getByRole("article")).toHaveCount(expected, { timeout: 120_000 });
}

test("every sequence opens as a flowsheet, and its file gives the same numbers in another browser", async ({ page }) => {
  const errors = watchErrors(page);
  await openFile(page, QUICK);
  for (const structure of ["A/BC, B/C", "AB/C, A/B"]) {
    await page.getByRole("tab", { name: "Alkanes" }).click();
    await compare(page, "Distillation sequences", "Compare");
    const card = page.getByRole("article", { name: structure });
    await expect(card.getByText("kept", { exact: true })).toBeVisible({ timeout: 120_000 }); // the screening has judged it
    await expect(card.getByText("No verdict", { exact: true })).toBeVisible({ timeout: 60_000 }); // no rigorous solution, so no verdict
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
  await openFile(page, QUICK);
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

test("six-component screening filters and compares on a phone", async ({ page }) => {
  const errors = watchErrors(page);
  await page.setViewportSize({ width: 390, height: 844 });
  await openFile(page, feed("pentane", "hexane", "heptane", "octane", "nonane", "decane"));
  await compare(page, "Distillation sequences", "Compare", undefined, 42);
  const list = page.getByRole("region", { name: "Sequences", exact: true });
  await expect(list.getByText("Not validated", { exact: true })).toHaveCount(42);
  await list.getByRole("combobox", { name: "First split" }).selectOption("ABCDE/F");
  await expect(list.getByText("Showing 14 of 42 sequences")).toBeVisible();
  const candidates = list.getByRole("article");
  await candidates.first().getByRole("checkbox").check();
  await candidates.last().getByRole("checkbox").check();
  await list.getByRole("button", { name: "Compare selected" }).click();
  const selected = list.getByRole("region", { name: "Compare selected" }).getByRole("article");
  await expect(selected).toHaveCount(2);
  const [first, second] = await Promise.all([selected.first().boundingBox(), selected.last().boundingBox()]);
  expect(first!.x).toBeCloseTo(second!.x);
  expect(second!.y).toBeGreaterThanOrEqual(first!.y + first!.height);
  expect(await list.evaluate((node) => node.scrollWidth <= node.clientWidth + 1)).toBe(true);

  const card = selected.last();
  const structure = (await card.getAttribute("aria-label"))!;
  const download = page.waitForEvent("download");
  await card.getByRole("button", { name: "Save as file" }).click();
  const saved = JSON.parse(await readFile(await (await download).path(), "utf8"));
  expect(saved.components).toHaveLength(6);
  expect(saved.units.filter((unit: { type: string }) => unit.type === "shortcut_column")).toHaveLength(5);
  await card.getByRole("button", { name: "Open as flowsheet" }).click();
  await expect(page.getByRole("tab", { name: `Sequence ${structure}` })).toHaveAttribute("aria-selected", "true");
  expect(errors).toEqual([]);
});

test("the rigorous solutions get costs, open with the numbers of the comparison, and the search stops on request", async ({ page }) => {
  test.setTimeout(600_000); // every flowsheet with two rigorous columns takes up to a minute here
  const errors = watchErrors(page);
  await openFile(page, feed("pentane", "hexane", "octane"));
  await compare(page, "Distillation sequences", "Compare", "0.95");
  const cards = page.getByRole("article");
  await expect(cards.getByText(/± [\d,.]+ USD\/year/)).toHaveCount(2, { timeout: 300_000 });
  await expect(cards.getByText("No verdict", { exact: true })).toHaveCount(0);

  const card = page.getByRole("article", { name: "AB/C, A/B" });
  const purity = Number(await card.getByRole("row", { name: /^hexane/ }).getByRole("cell").nth(1).innerText());
  expect(purity).toBeGreaterThanOrEqual(0.95);
  const download = page.waitForEvent("download");
  await card.getByRole("button", { name: "Save as file" }).click();
  const saved = await readFile(await (await download).path(), "utf8");
  expect(saved).toContain('"distillation_column"');

  // Stop reaches the engine while it calculates: one run of eight, not all of them.
  const search = page.getByRole("region", { name: "Improve the designs" });
  await search.getByRole("button", { name: "Search" }).click();
  await expect(search.getByText("Run 1 of 8")).toBeVisible();
  await search.getByRole("button", { name: "Stop" }).click();
  await expect(search.getByText("1 run in the last search.")).toBeVisible({ timeout: 150_000 });

  await openFile(page, saved);
  await run(page);
  await page.goto("./#/results/streams");
  expect(Math.max(...await streamRow(page, "x hexane"))).toBeCloseTo(purity, 4);
  expect(errors).toEqual([]);
});
