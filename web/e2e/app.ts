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

/** Runs the flowsheet and waits for convergence. The first run also waits for the engine to load. */
export async function run(page: Page) {
  await page.getByRole("button", { name: "Run", exact: true }).click({ timeout: 120_000 });
  await expect(page.getByRole("contentinfo").getByText("Converged", { exact: true })).toBeVisible({ timeout: 120_000 });
}

/** Numbers of one row of the stream table, in the order of the streams. */
export async function streamRow(page: Page, quantity: string): Promise<number[]> {
  const row = page.getByRole("table", { name: "Stream table" }).first()
    .getByRole("row").filter({ has: page.getByRole("rowheader", { name: quantity, exact: true }) });
  await expect(row).toHaveCount(1);
  const cells = await row.getByRole("cell").allInnerTexts();
  return cells.slice(1).map((text) => Number(text.replaceAll(",", ""))); // the first cell is the unit
}
