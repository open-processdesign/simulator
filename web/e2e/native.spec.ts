import { readdirSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { expect, test, type Page } from "@playwright/test";
import en from "../locales/en.json" with { type: "json" };
import { run, watchErrors } from "./app";

/**
 * The browser and Python give the same numbers (T976). `engine/tests/saved_files` holds results that the engine wrote under
 * Python; `test_saved_files.py` keeps Python at them within 1e-6, so agreement here means agreement of the two.
 */
type Quantity = { value: number; unit: string };
type State = Record<string, Quantity | Record<string, number>>;
type Results = { streams: Record<string, State>; units: Record<string, State> };
type Kept = Results & { file: { thermo: object; name: string }; binary_parameters: object[] };

const FOLDER = fileURLToPath(new URL("../../engine/tests/saved_files/", import.meta.url));
// The two hot plants from the later folder: a correction of the engine changed their first results (D740).
const NAMES = ["0.1.0/flash-drum", "2026-12-24-2/hda-recycle-loop", "2026-12-24-2/water-gas-shift-equilibrium", "0.1.0/benzene-toluene-column"];
/** Noise around zero is not a different result; as in test_saved_files.py. */
const FLOOR: Record<string, number> = { W: 1, Pa: 1, K: 1, "mol/s": 1e-6 };

const kept = (name: string) => JSON.parse(readFileSync(`${FOLDER}${name}.opd.json`, "utf8")) as Kept;

async function open(page: Page, record: Kept) {
  const file = { ...record.file, thermo: { ...record.file.thermo, binary_parameters: record.binary_parameters.map((p) => ({ ...p, source: "user" })) } };
  await page.getByRole("button", { name: "File", exact: true }).click();
  await page.locator('input[type="file"][accept*="json"]').first()
    .setInputFiles({ name: "kept.opd.json", mimeType: "application/json", buffer: Buffer.from(JSON.stringify(file)) });
}

/** The screen rounds, so the last results are taken from the answers of the engine to the page, with every digit. */
async function listen(page: Page) {
  await page.addInitScript(() => {
    const Original = window.Worker;
    window.Worker = class extends Original {
      constructor(url: string | URL, options?: WorkerOptions) {
        super(url, options);
        this.addEventListener("message", ({ data }) => {
          const found = data?.result?.document?.results;
          if (found?.streams) (window as unknown as { lastResults: unknown }).lastResults = found;
        });
      }
    };
  });
}

const results = (page: Page) => page.evaluate(() => (window as unknown as { lastResults: unknown }).lastResults) as Promise<Results>;

/** Every quantity of the record that differs by more than 1e-6. */
function differences(now: Results, then: Results) {
  const wrong: unknown[] = [];
  for (const part of ["streams", "units"] as const)
    for (const [id, state] of Object.entries(then[part]))
      for (const [name, value] of Object.entries(state)) {
        const found = now[part][id]?.[name];
        if (name === "mole_fractions") {
          for (const [component, x] of Object.entries(value as Record<string, number>))
            if (!(Math.abs((found as Record<string, number>)[component] - x) <= 1e-6)) wrong.push([id, component, x]);
        } else if (typeof (value as Quantity).value === "number") {
          const { value: a, unit } = value as Quantity;
          if (!(Math.abs((found as Quantity | undefined)!.value - a) <= 1e-6 * Math.max(Math.abs(a), FLOOR[unit] ?? 1e-3))) wrong.push([id, name, a, found]);
        }
      }
  return wrong;
}

test("gives the numbers of the engine under Python", async ({ page }) => {
  expect(readdirSync(FOLDER, { recursive: true }).map((name) => String(name).replace(/\\/g, "/"))).toEqual(expect.arrayContaining(NAMES.map((name) => `${name}.opd.json`)));
  const errors = watchErrors(page);
  await listen(page);
  await page.goto("./");
  for (const name of NAMES) {
    const record = kept(name);
    await open(page, record);
    await run(page);
    expect(differences(await results(page), record), name).toEqual([]);
  }
  expect(errors).toEqual([]);
});

test("solves without a network after one visit, with the same numbers", async ({ page, context }) => {
  const record = kept("0.1.0/flash-drum");
  await listen(page);
  await page.goto("./");
  await page.evaluate(async () => { await navigator.serviceWorker.ready; });
  await page.reload(); // from here on the service worker keeps what the page loads
  await open(page, record);
  await run(page);
  await context.setOffline(true);
  await page.reload();
  await open(page, record);
  await run(page);
  expect(differences(await results(page), record)).toEqual([]);
  await page.goto("./#/analysis/vessel");
  const analysis = page.locator("main");
  await expect(analysis.getByText(en.analysis.vessel.intro)).toBeVisible();
});
