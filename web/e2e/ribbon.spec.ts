import { expect, test } from "@playwright/test";

const twoFeeds = {
  format: "opd-flowsheet", version: "0.1", name: "Ribbon two feeds",
  components: [{ id: "benzene", name: "Benzene", cas: "71-43-2" }],
  thermo: { package: "PR" },
  units: [{ id: "FEED-1", type: "feed" }, { id: "FEED-2", type: "feed" }],
  streams: [],
  layout: { "FEED-1": { x: 0, y: 0 }, "FEED-2": { x: 180, y: 0 } },
};

test("finds Turkish commands on an English workspace using the keyboard", async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem("opd.tour", "done");
    localStorage.setItem("opd.language", "en");
  });
  await page.goto("./");
  await expect(page.getByRole("toolbar", { name: "Commands" })).toBeVisible();
  const find = page.getByRole("dialog", { name: "Search commands and objects" });
  const search = find.getByRole("searchbox");
  await page.keyboard.press("Control+k");
  await expect(search).toBeFocused();
  await page.keyboard.type("Izgara");
  await expect(find.getByRole("button", { name: /^Grid/ })).toBeVisible();
  await page.keyboard.press("Enter");
  await expect(find).toHaveCount(0);
  await expect.poll(() => page.evaluate(() => JSON.parse(localStorage.getItem("opd.workspace") ?? "{}").grid)).toBe(false);
  await page.keyboard.press("Control+k");
  await page.keyboard.type("Calisma alanini sifirla");
  await expect(find.getByRole("button", { name: /^Reset workspace/ })).toBeVisible();
  await page.keyboard.press("Enter");
  await expect.poll(() => page.evaluate(() => JSON.parse(localStorage.getItem("opd.workspace") ?? "{}").grid)).toBe(true);
});

for (const width of [1440, 1024, 390]) {
  test(`ribbon commands and feed settings at ${width} CSS px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 844 });
    await page.addInitScript(() => {
      localStorage.setItem("opd.tour", "done");
      localStorage.setItem("opd.language", "en");
    });
    await page.goto("./");
    await page.getByRole("button", { name: "File", exact: true }).click();
    await page.locator('input[type="file"][accept*="json"]').first().setInputFiles({
      name: "ribbon.opd.json", mimeType: "application/json", buffer: Buffer.from(JSON.stringify(twoFeeds)),
    });
    const feed = page.locator('.react-flow__node[data-id="FEED-2"]');
    await expect(feed).toBeVisible();
    await expect(page.locator(".react-flow__edge")).toHaveCount(0);

    if (width === 390) {
      await expect(page.getByRole("toolbar", { name: "Commands" })).toHaveCount(0);
      const more = page.getByRole("banner").getByRole("button", { name: "More" });
      await more.click();
      const sheet = page.getByRole("dialog", { name: "More" });
      await expect(sheet.getByRole("button", { name: "Next input" })).toBeVisible();
      await expect(sheet.getByRole("button", { name: "PDF" })).toBeDisabled();
      await sheet.getByRole("button", { name: "Piping and instrumentation diagram" }).click();
      await expect(more).toBeFocused();
      await feed.click();
      await page.getByRole("group", { name: "FEED-2", exact: true }).getByRole("button", { name: "Settings" }).click();
    } else {
      const ribbon = page.getByRole("toolbar", { name: "Commands" });
      const tabs = page.getByRole("tablist", { name: "Commands" });
      const home = tabs.getByRole("tab", { name: "Home" });
      const next = ribbon.getByRole("button", { name: "Next input" });
      const pinned = await next.boundingBox();
      if (width === 1440) {
        for (const name of ["Run", "Run selected", "Streams", "Unit results", "Create chart", "Excel", "Report"]) {
          const button = ribbon.getByRole("button", { name, exact: true });
          await expect(button).toBeInViewport({ ratio: 1 });
        }
        await expect(ribbon.getByRole("button", { name: "Run selected" })).toHaveAccessibleDescription(/Select one equipment unit/);
      }
      await home.focus();
      await page.keyboard.press("ArrowRight");
      await page.keyboard.press("ArrowRight");
      const flowsheet = tabs.getByRole("tab", { name: "Flowsheet" });
      await expect(flowsheet).toBeFocused();
      expect((await next.boundingBox())?.x).toBe(pinned?.x);
      if (width === 1024) {
        const drawing = ribbon.getByRole("button", { name: "Drawing", exact: true });
        await drawing.focus();
        await drawing.press("ArrowDown");
        const menu = page.getByRole("menu", { name: "Drawing" });
        await expect(menu.getByRole("menuitemcheckbox", { name: "Process flow diagram" })).toBeFocused();
        await page.keyboard.press("ArrowDown");
        await expect(menu.getByRole("menuitemcheckbox", { name: "Piping and instrumentation diagram" })).toBeFocused();
        await page.keyboard.press("Escape");
        await expect(drawing).toBeFocused();
        await drawing.press("ArrowUp");
        await menu.getByRole("menuitemcheckbox", { name: "Piping and instrumentation diagram" }).click();
      } else {
        await ribbon.getByRole("button", { name: "Piping and instrumentation diagram" }).click();
      }
      await feed.click();
      await expect(flowsheet).toHaveAttribute("aria-selected", "true");
      const context = tabs.getByRole("tab", { name: "Unit FEED-2" });
      await context.click();
      if (width === 1024) await ribbon.getByRole("button", { name: "Open", exact: true }).click();
      const resultRole = width === 1024 ? "menuitem" : "button";
      await expect(ribbon.getByRole(resultRole, { name: "Results", exact: true })).toHaveAccessibleDescription("No current results are available.");
      await ribbon.getByRole(resultRole, { name: /Settings/ }).click();
    }

    const editor = page.getByRole("dialog", { name: "Settings of FEED-2" });
    await expect(editor.getByRole("textbox", { name: "Temperature" })).toBeVisible();
    await expect(editor.getByText("Still needed:", { exact: false })).toBeVisible();
    await editor.getByRole("button", { name: "Close", exact: true }).last().click();

    if (width !== 390) {
      const ribbon = page.getByRole("toolbar", { name: "Commands" });
      if (width === 1024) await ribbon.getByRole("button", { name: "Edit", exact: true }).click();
      await ribbon.getByRole(width === 1024 ? "menuitem" : "button", { name: "Delete", exact: true }).click();
      const normal = page.getByRole("tablist", { name: "Commands" }).getByRole("tab", { name: "Flowsheet" });
      await expect(normal).toBeFocused();
      await expect(feed).toHaveCount(0);
    }
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
  });
}
