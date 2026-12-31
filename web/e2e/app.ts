import { readFile } from "node:fs/promises";
import { expect, type Page } from "@playwright/test";

/** Collects what must never happen: uncaught errors in the page. */
export function watchErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  return errors;
}

/** Opens an example from the File menu by its title. */
export async function openExample(page: Page, title: string) {
  await page.getByRole("button", { name: "File", exact: true }).click();
  await page.getByRole("menuitem", { name: title }).click();
  const skip = page.getByRole("button", { name: "Skip", exact: true });
  if (await skip.isVisible()) await skip.click();
}

/** Opens a page of the app without loading it again. WebKit reloads on `goto` to the address already shown, and a run is gone after a reload. */
export async function show(page: Page, route: string) {
  if (new URL(page.url()).hash !== route) await page.goto(`./${route}`);
}

/** Runs the flowsheet and waits for convergence. The first run also waits for the engine to load. */
export async function run(page: Page) {
  await page.getByRole("button", { name: "Run", exact: true }).click({ timeout: 120_000 });
  await expect(page.getByTestId("run-state")).toHaveText("Current", { timeout: 120_000 });
}

/** Numbers of one row of the stream table, in the order of the streams. */
export async function streamRow(page: Page, quantity: string): Promise<number[]> {
  const row = page.getByRole("table", { name: "Stream table" }).first()
    .getByRole("row").filter({ has: page.getByRole("rowheader", { name: quantity, exact: true }) });
  await expect(row).toHaveCount(1);
  const cells = await row.getByRole("cell").allInnerTexts();
  return cells.slice(1).map((text) => Number(text.replaceAll(",", ""))); // the first cell is the unit
}

/** Changes the language in the list on the desktop page; the list is found by its values, since its label is translated. */
export async function chooseLanguage(page: Page, language: string) {
  await page.locator('select:has(option[value="tr"]):visible').first().selectOption(language);
  await expect(page.locator("html")).toHaveAttribute("lang", language);
}

/** The flowsheet as *Save as file* writes it, in the English app. */
export async function savedFile(page: Page): Promise<unknown> {
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Save as file" }).click();
  return JSON.parse(await readFile(await (await download).path(), "utf8"));
}
