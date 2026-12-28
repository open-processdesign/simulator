import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { EXAMPLES } from "@/examples";
import { fakeEngine, renderWithApp } from "@/test/render";
import { StudyBudget } from "./StudyBudget";
import { parseDocument } from "@/state/persistence";

const download = vi.hoisted(() => vi.fn());
vi.mock("@/state/persistence", async original => ({ ...await original<object>(), downloadDocument: download }));

it("requests the comparison and saves the selected project with its own settings", async () => {
  const doc = EXAMPLES.find(e => e.file === "flash-drum.opd.json")!.doc;
  const designs = [330, 340].map(value => {
    const document = structuredClone(doc);
    document.name += " " + value;
    const input = { kind: "stream", id: "S1", field: "temperature" };
    const q = { value, unit: "K" };
    document.streams.find(s => s.id === "S1")!.state!.temperature = q;
    return { document, output: input, objective: q, settings: [{ input, value: q }],
      constraints: [{ observe: input, lower: 300, upper: 350, actual: q }] };
  });
  const calculate = vi.fn(async () => ({ ok: true, issues: [], paused: false, solves: 3, designs }));
  renderWithApp(<StudyBudget mode="optimize" request={{}} doc={doc} />, doc, () => ({ ...fakeEngine(), calculate }) as never);
  fireEvent.click(screen.getByRole("checkbox"));
  await waitFor(() => expect(screen.getByRole("button", { name: "Run a preview" })).toBeEnabled());
  fireEvent.click(screen.getByRole("button", { name: "Run a preview" }));
  fireEvent.click(await screen.findByRole("button", { name: "Save 2" }));
  expect(calculate).toHaveBeenCalledWith("study_step", doc, expect.objectContaining({
    request: expect.objectContaining({ compare_designs: true }) }));
  expect(download).toHaveBeenCalledWith(designs[1].document);
  expect(parseDocument(JSON.stringify(download.mock.calls[0][0]))).toMatchObject({ ok: true, doc: designs[1].document });
});
