import { expect, test } from "@playwright/test";
import { run, streamRow } from "./app";

test("enters an ethanol–water feed before connecting it and solves the flowsheet", async ({ page }) => {
  await page.goto("./");
  const skip = page.getByRole("button", { name: "Skip", exact: true });
  if (await skip.isVisible()) await skip.click();
  const palette = page.getByRole("complementary", { name: "Units", exact: true });
  await palette.getByRole("button", { name: "Feed", exact: true }).click();
  const feed = page.locator('.react-flow__node[data-id="FEED-1"]');
  await feed.dblclick();
  const window = page.getByRole("dialog", { name: "Settings of FEED-1" });
  const search = window.getByRole("searchbox", { name: "Add component" });
  for (const component of ["ethanol", "water"]) {
    await search.fill(component);
    await window.getByRole("button", { name: new RegExp(`^${component}\\b`, "i") }).click();
  }
  const fields = [["Feed name", "Fresh feed"], ["Temperature", "25"], ["Pressure", "1"], ["Total flow", "1000"], ["ethanol", "0.1"], ["water", "0.9"]];
  for (const [label, value] of fields) {
    const entry = window.getByRole("textbox", { name: new RegExp(`^${label}$`, "i") });
    await entry.fill(value);
    await entry.press("Enter");
  }
  await expect(page.locator(".react-flow__edge")).toHaveCount(0);
  await expect(window.getByLabel("Temperature unit")).toHaveValue("0");
  await expect(window.getByLabel("Pressure unit")).toHaveValue("0");
  await expect(window.getByLabel("Flow unit")).toHaveValue("0");
  await expect(window.getByText("Still needed:", { exact: false })).toHaveCount(0);
  await window.getByRole("button", { name: "Close", exact: true }).last().click();
  await feed.click({ button: "right" });
  const menu = page.getByRole("menu");
  await menu.getByRole("menuitem", { name: /add.*after/i }).click();
  await menu.getByRole("button", { name: "Product", exact: true }).click();
  await expect(page.locator(".react-flow__edge")).toHaveCount(1);
  await feed.dblclick();
  for (const [label, value] of fields) {
    await expect(window.getByRole("textbox", { name: new RegExp(`^${label}$`, "i") })).toHaveValue(value);
  }
  await window.getByRole("button", { name: "Close", exact: true }).last().click();
  await run(page);
  await page.goto("./#/results/streams");
  expect(await streamRow(page, "Temperature")).toEqual([298.15]);
  expect(await streamRow(page, "Pressure")).toEqual([101325]);
  expect((await streamRow(page, "Molar flow"))[0]).toBeCloseTo(1000 / 3.6, 3);
  expect(await streamRow(page, "x ethanol")).toEqual([0.1]);
  expect(await streamRow(page, "x water")).toEqual([0.9]);
});
