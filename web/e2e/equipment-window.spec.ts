import { expect, test, type Locator } from "@playwright/test";
import { run, streamRow } from "./app";

async function enter(window: Locator, fields: Record<string, string>) {
  for (const [name, value] of Object.entries(fields)) {
    const field = window.getByRole("textbox", { name, exact: true });
    await field.fill(value);
    await field.press("Enter");
  }
}

test("specifies and connects a feed, pump, mixer, heater and column from their windows", async ({ page }) => {
  await page.goto("./");
  const skip = page.getByRole("button", { name: "Skip", exact: true });
  if (await skip.isVisible()) await skip.click();
  const palette = page.getByRole("complementary", { name: "Units", exact: true });
  const open = async (id: string) => {
    await page.locator(`.react-flow__node[data-id="${id}"]`).dblclick();
    const window = page.getByRole("dialog", { name: `Settings of ${id}` });
    await expect(window).toBeVisible();
    return window;
  };
  const close = (window: Locator) => window.getByRole("button", { name: "Close", exact: true }).last().click();
  const connect = (window: Locator, port: string, unit: string, otherPort: string) =>
    window.getByRole("combobox", { name: `Connect ${port} to`, exact: true }).selectOption(JSON.stringify([unit, otherPort]));

  for (const unit of ["Feed", "Pump", "Mixer", "Heater / Cooler", "Shortcut column", "Product", "Product"]) {
    await palette.getByRole("button", { name: unit, exact: true }).click();
  }
  await page.getByRole("button", { name: /^Fit drawing \d+%$/ }).click();
  const feed = await open("FEED-1");
  const search = feed.getByRole("searchbox", { name: "Add component" });
  for (const component of ["ethanol", "water"]) {
    await search.fill(component);
    await feed.getByRole("button", { name: new RegExp(`^${component}\\b`, "i") }).click();
  }
  await enter(feed, { Temperature: "25", Pressure: "1", "Total flow": "1000", ethanol: "0.1", water: "0.9" });
  await connect(feed, "out", "P-1", "in");
  await close(feed);

  const pump = await open("P-1");
  await expect(pump.getByRole("tab", { name: "Inputs", selected: true })).toBeVisible();
  await enter(pump, { Pressure: "111457.5", Efficiency: "1" });
  await connect(pump, "out", "M-1", "in1");
  await expect(pump.locator("footer").getByRole("status")).toHaveText("Ready");
  await close(pump);

  const mixer = await open("M-1");
  await connect(mixer, "out", "H-1", "in");
  await close(mixer);

  const heater = await open("H-1");
  await expect(heater.locator("footer").getByRole("status")).toContainText("is missing");
  await enter(heater, { Temperature: "343.15" });
  await connect(heater, "out", "T-1", "in");
  await close(heater);

  const column = await open("T-1");
  await column.getByRole("combobox", { name: "Light key", exact: true }).selectOption("ethanol");
  await column.getByRole("combobox", { name: "Heavy key", exact: true }).selectOption("water");
  for (const [name, value] of [["lk_recovery", "0.95"], ["hk_recovery", "0.999"], ["reflux_ratio_factor", "1.5"], ["pressure", "101325"]]) {
    const field = column.locator(`[data-field="${name}"]`);
    await field.fill(value);
    await field.press("Enter");
  }
  await connect(column, "distillate", "PROD-1", "in");
  await connect(column, "bottoms", "PROD-2", "in");
  await expect(column.locator("footer").getByRole("status")).toHaveText("Ready");
  await close(column);
  await expect(page.locator(".react-flow__edge")).toHaveCount(6);

  await run(page);
  const product = await open("PROD-1");
  await product.getByRole("tab", { name: "Results" }).click();
  const productFlow = product.getByRole("rowheader", { name: "Molar flow", exact: true });
  await expect(productFlow).toBeVisible();
  await product.getByRole("tab", { name: "Inputs" }).click();
  await product.getByRole("button", { name: "S5", exact: true }).click();
  await expect(page.getByRole("dialog", { name: "Settings of S5" }).getByRole("rowheader", { name: "Molar flow" })).toBeVisible();
  await page.goto("./#/results/streams");
  expect(Math.abs((await streamRow(page, "Pressure"))[1] - 111457.5)).toBeLessThanOrEqual(1);
  expect((await streamRow(page, "Temperature"))[3]).toBeCloseTo(343.15, 2);
  const flow = await streamRow(page, "Molar flow");
  expect(flow[4] + flow[5]).toBeCloseTo(1000 / 3.6, 2);
});
