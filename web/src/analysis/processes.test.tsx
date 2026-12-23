import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { EngineClient } from "@/engine/client";
import flash from "../../../examples/flash-drum.opd.json";
import type { Flowsheet } from "@/opd/types";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";
import { diffProcesses } from "./processDiff";

const doc = flash as unknown as Flowsheet;
const copy = () => structuredClone(doc);
const drum = doc.units.find((u) => u.type === "flash")!.id;
const feed = doc.streams.find((s) => s.state?.temperature)!;

it("finds no difference in a copy, whatever the order or the rounding (T317)", () => {
  const b = copy();
  b.units.reverse();
  b.streams.reverse();
  b.name = "Other";
  b.layout = {};
  b.streams.find((s) => s.id === feed.id)!.state!.temperature!.value *= 1 + 1e-13;
  expect(diffProcesses(doc, b)).toEqual([]);
});

it("names every input that differs once", () => {
  const b = copy(), [c1] = b.components;
  b.thermo.package = "SRK";
  b.thermo.binary_parameters = [{ i: c1.id, j: b.components[1].id, name: "kij", value: 0.02, source: "user" }];
  const state = b.streams.find((s) => s.id === feed.id)!.state!;
  state.temperature = { value: 333, unit: "K" };
  delete state.mole_fractions![c1.id];
  b.units.find((u) => u.id === drum)!.options = { reactions: [{}, {}] };
  b.units.push({ id: "P-9", type: "pump" });
  const found = diffProcesses(doc, b);
  const of = (field: string) => found.filter((d) => d.field === field);
  expect(of("thermo")).toMatchObject([{ before: doc.thermo.package, after: "SRK" }]);
  expect(of("pair")).toMatchObject([{ id: "kij", detail: `${c1.id}–${b.components[1].id}`, after: 0.02 }]);
  expect(of("temperature")).toMatchObject([{ group: "stream", id: feed.id, after: { value: 333, unit: "K" } }]);
  expect(of("mole_fraction")).toMatchObject([{ detail: c1.id, before: feed.state!.mole_fractions![c1.id], after: 0 }]);
  expect(of("reactions")).toMatchObject([{ id: drum, before: undefined, after: { entries: 2 } }]);
  expect(of("")).toEqual([{ group: "unit", id: "P-9", field: "", before: undefined, after: "pump" }]);
  expect(found).toHaveLength(6);
});

it("opens a file, lists the inputs and solves both", async () => {
  const b = { ...copy(), name: "Hotter feed" };
  b.streams.find((s) => s.id === feed.id)!.state!.temperature = { value: 400, unit: "K" };
  const simulate = vi.fn(async (d: Flowsheet) => ({ ms: 1, result: { converged: true, issues: [], document: { results: { converged: true,
    streams: { [feed.id]: { temperature: { value: d.name === "Hotter feed" ? 400 : 390, unit: "K" } } },
    units: { [drum]: { duty: { value: d.name === "Hotter feed" ? 1500 : 1000, unit: "W" } } } } } } }));
  renderWithApp(<AnalysisPage />, doc, (): EngineClient => ({ ...fakeEngine(), simulate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Compare processes" }));
  expect(screen.getByRole("button", { name: "Solve both" })).toBeDisabled();
  const input = screen.getByLabelText("Open a file", { selector: "input" });
  fireEvent.change(input, { target: { files: [new File(["{}"], "wrong.json")] } });
  expect(await screen.findByRole("alert")).toHaveTextContent("wrong.json");
  fireEvent.change(input, { target: { files: [new File([JSON.stringify(b)], "b.json")] } });
  const inputs = await screen.findByRole("region", { name: "Different inputs" });
  expect(within(inputs).getByRole("row", { name: new RegExp(`^${feed.id} · Temperature`) })).toHaveTextContent("400.00 K");
  const solve = screen.getByRole("button", { name: "Solve both" });
  await waitFor(() => expect(solve).toBeEnabled());
  fireEvent.click(solve);
  const units = await screen.findByRole("region", { name: "Unit results" });
  expect(within(units).getByRole("row", { name: new RegExp(`^${drum} · Duty`) })).toHaveTextContent("50.0 %");
  expect(simulate).toHaveBeenCalledTimes(2);
});
