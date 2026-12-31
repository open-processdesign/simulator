import { expect, test, type Locator } from "@playwright/test";
import { streamRow } from "./app";

async function center(locator: Locator) {
  const box = await locator.boundingBox();
  if (!box) throw new Error("Touch target has no box");
  return { x: Math.round(box.x + box.width / 2), y: Math.round(box.y + box.height / 2) };
}

for (const viewport of [{ width: 375, height: 812 }, { width: 768, height: 1024 }]) {
  test.describe(`touch at ${viewport.width}×${viewport.height} (V10)`, () => {
    test.use({ viewport, hasTouch: true, actionTimeout: 10_000 });
    test("add, edit, connect, pan, pinch, run and read results", async ({ page, context, browserName }) => {
      test.skip(browserName !== "chromium", "Raw multi-touch input uses Chromium CDP");
      const phone = viewport.width === 375;
      const cdp = await context.newCDPSession(page);
      const gesture = async (start: { x: number; y: number }[], end: { x: number; y: number }[]) => {
        await cdp.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: start });
        for (let step = 1; step <= 8; step++) {
          const touchPoints = start.map((p, i) => ({
            x: p.x + (end[i].x - p.x) * step / 8, y: p.y + (end[i].y - p.y) * step / 8,
          }));
          await cdp.send("Input.dispatchTouchEvent", { type: "touchMove", touchPoints });
        }
        await cdp.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
      };

      await page.addInitScript(() => localStorage.setItem("opd.tour", "done"));
      await page.goto("./");
      expect(await page.evaluate(() => innerWidth)).toBe(viewport.width);
      const palette = page.getByRole("complementary", { name: "Units", exact: true });
      const drawing = page.locator(".react-flow").first();
      const feed = drawing.locator('.react-flow__node[data-id="FEED-1"]');
      const product = drawing.locator('.react-flow__node[data-id="PROD-1"]');
      const ribbon = page.getByRole("toolbar", { name: "Commands" });
      const add = async (type: string) => {
        if (phone) {
          await page.getByRole("button", { name: "Add", exact: true }).tap();
        } else {
          await page.getByRole("group", { name: "Drawing tools" }).getByRole("button", { name: "Properties", exact: true }).tap();
          await page.getByRole("tab", { name: "Units", exact: true }).tap();
        }
        await palette.getByRole("button", { name: type, exact: true }).tap();
      };
      await test.step("add feed and product", async () => {
        await add("Feed");
        await expect(feed).toBeVisible();
        await add("Product");
        await expect(product).toBeVisible();
      });
      await test.step("open the feed window and enter feed values", async () => {
        await feed.locator("svg").first().tap();
        if (phone) {
          await page.getByRole("group", { name: "FEED-1", exact: true }).getByRole("button", { name: "Settings", exact: true }).tap();
        } else {
          await page.getByRole("tab", { name: "Unit FEED-1", exact: true }).tap();
          const open = ribbon.getByRole("button", { name: "Open", exact: true });
          if (await open.isVisible()) {
            await open.tap();
            await ribbon.getByRole("menuitem", { name: /Settings/ }).tap();
          } else {
            await ribbon.getByRole("button", { name: /Settings/ }).tap();
          }
        }
        const dialog = page.getByRole("dialog", { name: "Settings of FEED-1" });
        const search = dialog.getByRole("searchbox", { name: "Add component" });
        for (const component of ["ethanol", "water"]) {
          await search.tap();
          await search.fill(component);
          await dialog.getByRole("button", { name: new RegExp(`^${component}\\b`, "i") }).tap();
        }
        // Playwright supplies text as the OS keyboard would, then blurs by tapping the next field.
        for (const [label, value] of [["Temperature", "25"], ["Pressure", "1"], ["Total flow", "1000"], ["ethanol", "0.1"], ["water", "0.9"]]) {
          const field = dialog.getByRole("textbox", { name: new RegExp(`^${label}$`, "i") });
          await field.tap();
          await field.fill(value);
        }
        await dialog.getByRole("textbox", { name: "Temperature", exact: true }).tap();
        await expect(dialog.getByText("Still needed:", { exact: false })).toHaveCount(0);
        await dialog.getByRole("button", { name: "Close", exact: true }).last().tap();
        const closeDrawer = page.getByRole("button", { name: "Close", exact: true }).and(page.locator(".drawer-mask"));
        if (await closeDrawer.isVisible()) await closeDrawer.tap();
      });
      await test.step("connect the outlet to the inlet", async () => {
        if (phone) {
          const clear = page.getByRole("button", { name: "Clear selection" });
          if (await clear.isVisible()) await clear.tap();
          await page.getByRole("button", { name: "Fit", exact: true }).tap();
        } else {
          await page.getByRole("button", { name: /^Fit drawing \d+%$/ }).tap();
        }
        const outlet = await center(feed.locator('[data-handleid="out"]'));
        const inlet = await center(product.locator('[data-handleid="in"]'));
        await gesture([outlet], [inlet]);
        await expect(drawing.locator(".react-flow__edge")).toHaveCount(1);
      });
      await test.step("pan and pinch the drawing", async () => {
        const pane = drawing.locator(".react-flow__pane");
        const transform = () => drawing.locator(".react-flow__viewport").evaluate(node => {
          const matrix = new DOMMatrixReadOnly(getComputedStyle(node).transform);
          return { x: matrix.e, zoom: matrix.a };
        });
        const box = (await pane.boundingBox())!;
        const x = box.x + box.width / 2, y = box.y + 50;
        const before = await transform();
        await gesture([{ x, y }], [{ x: x + 60, y }]);
        await expect.poll(async () => (await transform()).x).toBeGreaterThan(before.x + 30);
        await gesture([{ x: x - 25, y }, { x: x + 25, y }], [{ x: x - 60, y }, { x: x + 60, y }]);
        await expect.poll(async () => (await transform()).zoom).toBeGreaterThan(before.zoom + 0.05);
      });
      await test.step("run and read the stream temperature", async () => {
        await page.getByRole("button", { name: "Run", exact: true }).tap({ timeout: 120_000 });
        await expect(page.getByTestId("run-state")).toHaveText("Current", { timeout: 120_000 });
        if (phone) {
          await page.getByRole("link", { name: "Results", exact: true }).tap();
          await page.getByRole("main").getByRole("button", { name: "All streams", exact: true }).tap();
        }
        // The tablet's dock already shows the stream table after Run.
        expect(await streamRow(page, "Temperature")).toEqual([298.15]);
      });
    });
  });
}
