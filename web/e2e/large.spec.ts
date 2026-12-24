import { expect, test } from "@playwright/test";
import { largePlant } from "../src/test/largePlant";
import { run, streamRow, watchErrors } from "./app";

// T1024. The limits are wide, for slow machines of the test service; the times are in the log.
for (const sections of [5, 10, 20]) {
  const doc = largePlant(sections);
  test(`draws, moves and solves a plant of ${doc.units.length} units`, async ({ page }) => {
    const errors = watchErrors(page);
    await page.goto("./");
    await page.getByRole("button", { name: "File", exact: true }).click();
    let start = Date.now();
    const lap = (what: string) => { console.log(`${doc.units.length} units: ${what} ${Date.now() - start} ms`); start = Date.now(); };
    await page.locator('input[type="file"][accept*="json"]').first().setInputFiles({ name: "plant.opd.json", mimeType: "application/json", buffer: Buffer.from(JSON.stringify(doc)) });
    await expect(page.locator(".react-flow__node")).toHaveCount(doc.units.length);
    await expect(page.locator("[data-stream]")).toHaveCount(doc.streams.length);
    expect(Date.now() - start).toBeLessThan(15_000);
    lap("drawn in");

    const box = (await page.locator('.react-flow__node[data-id="M-1"]').boundingBox())!;
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 3);
    await page.mouse.down();
    start = Date.now();
    await page.mouse.move(box.x + box.width / 2 + 60, box.y + box.height / 3 + 40, { steps: 30 });
    await page.evaluate(() => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done))));
    const moving = Date.now() - start;
    lap("30 steps of moving a unit in");
    await page.mouse.up();
    expect(moving).toBeLessThan(15_000);

    start = Date.now();
    await run(page);
    lap("engine loaded and solved in");
    await page.goto("./#/results/streams");
    const flows = await streamRow(page, "Molar flow");
    expect(flows).toHaveLength(doc.streams.length);
    // What enters leaves: the reaction keeps the number of moles.
    const sum = (part: (id: string) => boolean) => doc.streams.reduce((total, s, k) => total + (part(s.id) ? flows[k] : 0), 0);
    const last = `liquid${sections - 1}`;
    expect(sum((id) => /^(vent|product)/.test(id) || id === last) / sum((id) => id.startsWith("feed"))).toBeCloseTo(1, 3);
    expect(errors).toEqual([]);
  });
}
