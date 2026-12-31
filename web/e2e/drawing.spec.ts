import { mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { expect, test, type Locator, type Page, type TestInfo } from "@playwright/test";
import { openExample, run } from "./app";

const files = new URL("../../examples/", import.meta.url);
const examples = readdirSync(files).filter(file => file.endsWith(".opd.json")).map(file => ({
  file, name: (JSON.parse(readFileSync(new URL(file, files), "utf8")) as { name: string }).name,
}));
const canvas = (page: Page) => page.locator(".react-flow").first();
const viewport = (drawing: Locator) => drawing.locator(".react-flow__viewport");
const readZoom = (drawing: Locator) => viewport(drawing).evaluate(node =>
  new DOMMatrixReadOnly(getComputedStyle(node).transform).a);

async function zoomTo(drawing: Locator, target: number) {
  const current = await readZoom(drawing);
  if (Math.abs(current - target) < 0.001) return;
  // React Flow's wheel zoom multiplies the scale by 2^(-deltaY * 0.002).
  await drawing.locator(".react-flow__pane").evaluate((pane, deltaY) => {
    const r = pane.getBoundingClientRect();
    pane.dispatchEvent(new WheelEvent("wheel", {
      bubbles: true, cancelable: true, deltaY, clientX: r.x + r.width / 2, clientY: r.y + r.height / 2,
    }));
  }, -Math.log2(target / current) / 0.002);
  await expect.poll(() => readZoom(drawing)).toBeCloseTo(target, 2);
}

async function measure(drawing: Locator) {
  return drawing.evaluate(root => {
    const selectors = [
      ["unit tag", '[data-testid="unit-label"] > span:first-child'],
      ["unit name", '[data-testid="unit-label"] > span:nth-child(2)'],
      ["stream number", "[data-stream] > span:first-child"],
      ["stream conditions", '[data-stream] > [data-testid^="values-"]'],
      ["unit symbol", 'div:has(+ [data-testid="unit-label"])'],
      ["port", ".react-flow__handle"],
    ];
    const boxes = selectors.flatMap(([kind, selector], index) =>
      Array.from(root.querySelectorAll(selector)).flatMap(node => {
        const rect = node.getBoundingClientRect();
        if (!rect.width || !rect.height || getComputedStyle(node).visibility !== "visible") return [];
        const owner = node.closest("[data-stream], .react-flow__node");
        const id = owner?.getAttribute("data-stream") ?? owner?.getAttribute("data-id");
        const port = node.getAttribute("data-handleid");
        return [{ rect, text: index < 4, label: [kind, id, port].filter(Boolean).join(" ") }];
      }));
    const overlaps = boxes.flatMap((a, i) => boxes.slice(i + 1).flatMap(b =>
      (a.text || b.text) && a.rect.left < b.rect.right && a.rect.right > b.rect.left &&
        a.rect.top < b.rect.bottom && a.rect.bottom > b.rect.top
        ? [[a.label, b.label]] : []));
    return { overlaps, visibleText: boxes.filter(box => box.text).length };
  });
}

async function survey(page: Page, info: TestInfo, name: string) {
  const drawing = canvas(page);
  await expect(drawing.locator('div:has(+ [data-testid="unit-label"])').first()).toBeVisible();
  // Let the application's initial fit and font layout finish before sampling.
  await page.evaluate(async () => {
    await document.fonts.ready;
    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  });
  const counts = [];
  const pairs = [];
  for (const target of [null, 0.5, 0.69, 1, 1.5]) {
    if (target !== null) await zoomTo(drawing, target);
    await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
    const zoom = await readZoom(drawing);
    const { overlaps, visibleText } = await measure(drawing);
    expect(visibleText, `visible labels at ${zoom}`).toBeGreaterThan(0);
    // A unit without its tag cannot be told apart, so tags are never among the hidden labels.
    if (!process.env.DRAWING_BASELINE) expect(await drawing.locator('[data-testid="unit-label"] > span:first-child[data-label-hidden]').allTextContents(), `hidden tags at ${zoom}`).toEqual([]);
    counts.push(overlaps.length);
    pairs.push({ target: target ?? "fit", zoom, visibleText, overlaps });
  }
  console.log(`T1582 ${name} fit/50/69/100/150: ${counts.join("/")}`);
  const details = info.outputPath("overlaps.json");
  mkdirSync(info.outputDir, { recursive: true });
  writeFileSync(details, JSON.stringify(pairs, null, 2));
  await info.attach(name, { path: details, contentType: "application/json" });
  if (!process.env.DRAWING_BASELINE) expect(counts).toEqual([0, 0, 0, 0, 0]);
}

for (const { file, name } of examples) {
  test(`drawing boxes in ${file}`, async ({ page }, info) => {
    await page.addInitScript(() => localStorage.setItem("opd.tour", "done"));
    await page.goto("./");
    await openExample(page, name);
    await survey(page, info, file);
  });
}

test("drawing boxes in the solved HDA recycle loop", async ({ page }, info) => {
  const hda = examples.find(example => example.file === "hda-recycle-loop.opd.json")!;
  await page.goto("./");
  await openExample(page, hda.name);
  await run(page);
  await expect(canvas(page).locator('[data-testid^="values-"]').first()).toBeAttached();
  await survey(page, info, "solved HDA");
  if (!process.env.DRAWING_BASELINE) {
    const drawing = canvas(page);
    await zoomTo(drawing, 0.5);
    const suppressed = drawing.locator('[data-stream]:has(> [data-label-hidden][data-testid^="values-"])').first();
    const id = await suppressed.getAttribute("data-stream", { timeout: 5000 });
    await drawing.locator(`.react-flow__edge[data-id="${id}"]`).press("Enter");
    const inspector = page.getByRole("complementary", { name: `Stream ${id}`, exact: true });
    await expect(inspector).toBeVisible();
    const results = inspector.getByRole("tab", { name: "Results", exact: true });
    if (await results.isVisible()) await results.click();
    await expect(inspector.getByRole("term").filter({ hasText: /^Temperature$/ })).toBeVisible();
  }
});
