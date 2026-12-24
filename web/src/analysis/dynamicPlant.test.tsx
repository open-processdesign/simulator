import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import { fakeEngine, renderWithApp } from "@/test/render";
import { UnitSetProvider } from "@/units/UnitSetProvider";
import { AnalysisPage } from "./AnalysisPage";
import { keysOf, kindOf, newSetup, plantRequest, type Setup } from "./DynamicPlant";

const example = (file: string) => structuredClone(EXAMPLES.find((e) => e.file === file)!.doc);
const flash = example("flash-drum.opd.json");
const column = (unit: string, values: (number | null)[]) => ({ unit, values });

it("sends vessels, valves, controllers and conditions in SI units and draws the answer (T471, T484, T487)", async () => {
  const result = { ok: true, issues: [], values: { end_time: { value: 3600, unit: "s" }, material_error: { value: 1e-12, unit: "1" }, energy_error: { value: 1e-9, unit: "1" } },
    events: [{ time: 60, name: "change 1", target: "feed:S1:flow", value: 120 }],
    columns: { time: column("s", [0, 60, 3600]), "unit:F-101:temperature": column("K", [368, 367, 366]), "unit:F-101:pressure": column("Pa", [1e5, 1e5, 1e5]), "unit:F-101:level": column("m", [1.5, 1.6, 1.5]),
      "stream:S1:flow": column("mol/s", [100, 120, 120]), "stream:S1:x:benzene": column("1", [0.5, 0.5, 0.5]), "stream:S1:x:toluene": column("1", [0.5, 0.5, 0.5]),
      "stream:S2:flow": column("mol/s", [43, 44, 45]), "stream:S2:x:benzene": column("1", [0.6, 0.61, 0.62]), "stream:S2:x:toluene": column("1", [0.4, 0.39, 0.38]) } } as unknown as AnalysisResult;
  const calculate = vi.fn(async (..._: unknown[]) => result);
  renderWithApp(<UnitSetProvider initial="METRIC"><AnalysisPage /></UnitSetProvider>, structuredClone(flash), (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Dynamic plant with inventories" }));
  const button = screen.getByRole("button", { name: "Calculate" });
  expect(button).toBeDisabled();
  const choose = (name: string, value: string, at = 0) => fireEvent.change(screen.getAllByRole("combobox", { name })[at], { target: { value } });
  const type = (name: string, value: string, at = 0) => { const box = screen.getAllByRole("textbox", { name })[at]; fireEvent.change(box, { target: { value } }); fireEvent.blur(box); };
  choose("F-101 · liquid outlet", "valve");
  type("Pressure behind the valve (optional)", "0.5");
  choose("What changes", "feed:S1:temperature");
  type("New value", "100");
  fireEvent.click(screen.getByRole("button", { name: "Change" }));
  choose("What changes", "stop", 1);
  choose("When", "above", 1);
  choose("Measured value", "unit:F-101:level");
  type("Limit", "2.5");
  fireEvent.click(screen.getByRole("button", { name: "Controller" }));
  const loop = within(screen.getByText("Controller 1").closest("fieldset")!);
  fireEvent.change(loop.getByRole("combobox", { name: "Measured value" }), { target: { value: "unit:F-101:level" } });
  fireEvent.change(loop.getByRole("combobox", { name: "Moves" }), { target: { value: "outlet:F-101:liquid" } });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  await waitFor(() => expect(calculate).toHaveBeenCalled());
  expect(calculate.mock.calls[0][0]).toBe("dynamic_plant");
  expect(calculate.mock.calls[0][2]).toEqual({
    units: { "F-101": { diameter: 1.5, length: 3, level: 0.5 } }, streams: {}, outlets: { S3: { kind: "valve", opening: 0.5, pressure_behind: expect.closeTo(50000, 6) } }, duration: 3600,
    changes: [{ target: "feed:S1:temperature", value: 373.15, time: 60 }, { stop: true, when: { measure: "unit:F-101:level", above: true, value: 2.5 } }],
    controllers: [{ measure: "unit:F-101:level", output: "outlet:F-101:liquid", gain: 1, integral_time: 300 }] });
  expect(await screen.findByRole("img", { name: "F-101 · level" })).toBeInTheDocument();
  expect(screen.queryByRole("img", { name: "F-101 · Pressure" })).toBeNull(); // it does not move
  expect(screen.getByRole("img", { name: "S2 · composition" })).toBeInTheDocument();
  expect(screen.queryByRole("img", { name: "S1 · composition" })).toBeNull();
  expect(screen.getByRole("region", { name: "What happened" })).toHaveTextContent("S1 · molar flow");
});

it("offers what each unit has and keeps the units of every quantity", () => {
  const doc = example("benzene-toluene-rigorous-column.opd.json");
  const id = doc.units.find((u) => u.type === "distillation_column")!.id;
  const setup: Setup = { ...newSetup(doc), controllers: [{ measure: `unit:${id}:top_temperature`, output: `unit:${id}:reflux`, numbers: { gain: -1 } }] };
  const { put, measure } = keysOf(doc, setup);
  expect(put).toEqual(expect.arrayContaining([`unit:${id}:duty`, `unit:${id}:reflux`, `outlet:${id}:distillate`, "setpoint:0"]));
  expect(put).not.toContain(`unit:${id}:coolant_temperature`);
  setup.units[id].condenser_UA = 1e5;
  expect(keysOf(doc, setup).put).toContain(`unit:${id}:coolant_temperature`);
  expect(measure).toContain(`unit:${id}:drum_level`);
  expect([`unit:${id}:duty`, `unit:${id}:reflux`, "setpoint:0", `unit:${id}:drum_level`, "stream:S1:x:benzene", `outlet:${id}:bottoms`].map((k) => kindOf(k, doc, setup, [`unit:${id}:top_temperature`])))
    .toEqual(["power", "molar_flow", "temperature", "length", "fraction", "molar_flow"]);
  setup.units[id].tray_area = 1;
  expect((plantRequest(doc, setup).units as Record<string, object>)[id]).not.toHaveProperty("stage_holdup");
});

it("puts a tank into a stream and a loop on its level", () => {
  const setup: Setup = { ...newSetup(flash), streams: { S3: { model: "tank", diameter: 1, length: 2, level: 0.5 } }, outlets: { S3: { kind: "valve", opening: 0.5 } } };
  const { put, measure } = keysOf(flash, setup);
  expect(put).toContain("outlet:in S3:out");
  expect(kindOf("outlet:in S3:out", flash, setup)).toBe("fraction");
  expect(measure).toEqual(expect.arrayContaining(["unit:in S3:level", "stream:S3':flow"]));
});

it("keeps the engine's test requests up to date", async () => {
  const first = (file: string, change: Setup["changes"][number], more: Partial<Setup> = {}) => {
    const doc = example(file);
    return { file, request: plantRequest(doc, { ...newSetup(doc), changes: [change], duration: 1200, ...more }) };
  };
  const loop = { measure: "unit:F-101:level", output: "outlet:F-101:liquid", numbers: { gain: -1, integral_time: 300 } };
  const requests = [
    first("flash-drum.opd.json", { target: "feed:S1:flow", value: 110, time: 60, ramp: 60 }, { outlets: { S3: { kind: "valve", opening: 0.5, pressure_behind: 5e4 } }, controllers: [loop], streams: { S2: { model: "line", volume: 0.1, cells: 5 } } }),
    first("benzene-toluene-rigorous-column.opd.json", { target: "unit:T-1:reflux", value: 90, time: 60 }),
    first("toluene-cooler-shell-and-tube.opd.json", { target: "feed:S1:temperature", value: 375, when: "above", measure: "unit:E-101:hot_temperature", level: 300 }),
  ];
  await expect(`${JSON.stringify(requests, null, 1)}\n`).toMatchFileSnapshot("../../../engine/tests/data/dynamic_plant_requests.json");
});
