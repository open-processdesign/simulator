import { expect, test } from "@playwright/test";

/** A stored flowsheet that the page cannot draw must not lead to an empty page at every start (T1019). */
test("a flowsheet that cannot be drawn is offered as a file and can be set aside", async ({ page }) => {
  await page.addInitScript(() => {
    if (sessionStorage.getItem("prepared")) return;
    sessionStorage.setItem("prepared", "yes");
    const doc = { format: "opd-flowsheet", version: "0.1", id: "broken", name: "Broken file", components: [], thermo: { package: "PR" },
      units: [null], streams: [] };
    localStorage.setItem("opd.documents.v1", JSON.stringify({ docs: [doc], index: 0 }));
  });
  await page.goto("./");
  await expect(page.getByRole("alert")).toBeVisible();
  const file = page.waitForEvent("download");
  await page.getByRole("button", { name: "Save the flowsheet" }).click();
  expect((await file).suggestedFilename()).toBe("broken-file.opd.json");
  await page.getByRole("button", { name: "Start without the open flowsheets" }).click();
  await expect(page.locator("main")).toBeVisible();
  await expect(page.getByRole("alert")).toHaveCount(0);
});
