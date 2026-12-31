import { mkdir } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { chromium, expect } from "@playwright/test";
import { openExample, run } from "../app.ts";

const baseURL = process.argv[2] ?? "http://localhost:4173/";
const directory = new URL("../../../docs/screenshots/", import.meta.url);
const executablePath = process.env.E2E_CHROME;
const browser = await chromium.launch(executablePath ? { executablePath } : {});

try {
  const page = await browser.newPage({
    baseURL,
    viewport: { width: 1440, height: 900 },
    deviceScaleFactor: 2,
    locale: "en-US",
    colorScheme: "light",
  });
  await page.addInitScript(() => {
    localStorage.setItem("opd.language", "en");
    localStorage.setItem("opd.tour", "done");
  });
  await page.goto("./");
  await expect(page.locator("html")).toHaveAttribute("lang", "en");
  await openExample(page, "Benzene-toluene flash drum");
  await run(page);
  await mkdir(directory, { recursive: true });

  await expect(page.locator(".react-flow__node").first()).toBeVisible();
  await capture(page, "readme-flowsheet.png");

  await page.goto("./#/results/streams");
  await expect(page.getByRole("table", { name: "Stream table" }).first()).toBeVisible();
  await expect(page.getByTestId("run-state")).toHaveText("Current");
  await capture(page, "readme-streams.png");

  await page.goto("./#/flowsheet");
  await openExample(page, "Toluene hydrodealkylation loop (simplified)");
  await run(page);
  await page.locator(".react-flow__controls-fitview").click();
  await page.waitForTimeout(800);
  await capture(page, "readme-hda.png");
} finally {
  await browser.close();
}

async function capture(page, filename) {
  // The check of the inputs ends a moment after the run; its dots belong in the picture.
  await expect(page.getByText("Inputs complete")).toBeVisible();
  await page.evaluate(async () => { await document.fonts.ready; });
  await page.screenshot({
    path: fileURLToPath(new URL(filename, directory)),
    animations: "disabled",
  });
}
