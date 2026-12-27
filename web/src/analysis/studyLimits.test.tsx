import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { EXAMPLES } from "@/examples";
import { fakeEngine, renderWithApp } from "@/test/render";
import { independentInputs, validRange } from "./studyLimits";
import { InputEffect } from "./InputEffect";

const doc = EXAMPLES.find(e => e.file === "flash-drum.opd.json")!.doc;
const feed = { kind: "stream" as const, id: "S1", field: "temperature" };
const output = { ...feed, id: "S2" };

it("excludes linked inputs and checks physical domains", () => {
  expect(independentInputs(doc).map(o => o.variable)).toContainEqual(feed);
  expect(independentInputs({ ...doc, study: { sets: [{ source: output, destination: feed }] } })
    .map(o => o.variable)).not.toContainEqual(feed);
  expect(validRange(doc, feed, 0, 300)).toBe(false);
  expect(validRange(doc, { ...feed, field: "vapor_fraction" }, 0, 1)).toBe(true);
  expect(validRange(doc, { ...feed, field: "efficiency" }, 0, 1)).toBe(false);
  const column = { ...doc, units: [{ ...doc.units[0], id: "C", type: "distillation_column",
    specs: { number_of_stages: { value: 12, unit: "1" }, feed_stage: { value: 7, unit: "1" } } }] };
  const tray = { kind: "unit" as const, id: "C", field: "feed_stage" };
  expect(validRange(column, tray, 2, 11)).toBe(true);
  expect(validRange(column, tray, 2, 12)).toBe(false);
  expect(validRange(column, tray, 2.5, 11)).toBe(false);
  expect(validRange(column, { ...tray, field: "number_of_stages" }, 7, 13)).toBe(false);
});

it("only measures the selected interval on request, on a copy", async () => {
  const rows = [350, 342].map(value => ({ outputs: [{ value, unit: "K" }] }));
  const simulate = vi.fn(async (_point: unknown) => ({ result: { converged: true,
    document: { results: { study: { sensitivity: { rows } } } } } }));
  const before = structuredClone(doc);
  renderWithApp(<InputEffect doc={doc} variable={feed} lower={330} upper={350} unit="K" objective={output} />,
    doc, () => ({ ...fakeEngine(), simulate }) as never);
  const button = screen.getByRole("button", { name: "Test both endpoints" });
  await waitFor(() => expect(button).toBeEnabled());
  expect(simulate).not.toHaveBeenCalled();
  fireEvent.click(button);
  await screen.findByText(/-8.00000 K/);
  expect(simulate.mock.calls[0][0]).toMatchObject({ study: { sensitivity: { variable: feed, values: [330, 350], observe: [output] } } });
  expect(doc).toEqual(before);
});
