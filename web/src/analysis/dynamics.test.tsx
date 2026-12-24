import { act, fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { AnalysisResult, PartialResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import { RunButton } from "@/results/RunButton";
import { fakeEngine, renderWithApp } from "@/test/render";
import { UnitSetProvider } from "@/units/UnitSetProvider";
import { AnalysisPage } from "./AnalysisPage";

const doc = EXAMPLES.find((e) => e.file === "flash-drum.opd.json")!.doc;
const q = (value: number, unit: string) => ({ value, unit });

it("asks for vessels, changes and a controller and draws the response (T159F2)", async () => {
  const result: AnalysisResult = { ok: true, issues: [], setpoints: [368], columns: { time: { unit: "s", values: [0, 10, 20] },
    output_0: { unit: "K", values: [368, 365, 367] }, manipulated_0: { unit: "Pa", values: [101325, 1e5, 9.9e4] } } };
  const calculate = vi.fn(async (..._: unknown[]) => result);
  const simulate = async () => ({ ms: 1, result: { converged: true, issues: [], document: { ...doc, results: {
    converged: true, streams: { S2: { temperature: q(368, "K") } }, units: {} } } } });
  renderWithApp(<UnitSetProvider initial="METRIC"><RunButton /><AnalysisPage /></UnitSetProvider>, structuredClone(doc), (): EngineClient => ({ ...fakeEngine(), simulate, calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Dynamic flowsheet" }));
  const run = screen.getByRole("button", { name: "Run" });
  await waitFor(() => expect(run).toBeEnabled());
  fireEvent.click(run);
  const button = screen.getByRole("button", { name: "Calculate" });
  expect(button).toBeDisabled();
  const choose = (name: string, value: string) => fireEvent.change(screen.getByRole("combobox", { name }), { target: { value } });
  await waitFor(() => expect(screen.getAllByRole("option", { name: "S2 · Temperature" }).length).toBeGreaterThan(0));
  choose("In stream", "S1");
  choose("Input", "stream|S1|temperature");
  choose("Result", "stream|S2|temperature");
  fireEvent.click(screen.getByRole("button", { name: "Controller" }));
  expect(button).toBeDisabled();
  choose("Keep this result", "stream|S2|temperature");
  const drum = doc.units.find((u) => u.type === "flash")!.id;
  choose("By changing this input", `unit|${drum}|pressure`);
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  expect(await screen.findByRole("img", { name: "S2 · Temperature" })).toBeInTheDocument();
  expect(screen.getByRole("img", { name: `${drum} · Pressure` })).toBeInTheDocument();
  const sent = calculate.mock.calls[0][2] as { controllers: { gain: number }[] };
  expect(sent).toMatchObject({ vessels: [{ stream: "S1", residence_time: 300 }], duration: 1800, steps: 150,
    changes: [{ time: 0, variable: { id: "S1", field: "temperature" } }], controllers: [{ integral_time: 300 }] });
  // The metric set shows bar and °C: a gain of 1 bar/°C is 1e5 Pa/K.
  expect(sent.controllers[0].gain).toBeCloseTo(1e5, 3);
});

it("converts the controller extensions to SI and shows response measures and a CSV trend (T232–T239)", async () => {
  const { request } = await import("./Dynamics");
  const T = { kind: "stream" as const, id: "S2", field: "temperature" };
  const P = { kind: "unit" as const, id: "F-1", field: "pressure" };
  const D = { kind: "unit" as const, id: "H", field: "duty" };
  // Display units: bar per Pa (1e-5) and °C per K (1).
  const slope = (v: { field: string }) => (v.field === "pressure" ? 1e-5 : v.field === "duty" ? 1e-3 : 1);
  expect(request({ measure: T, manipulate: P, gain: 2, rate_limit: 0.1, measurement_delay: 0, ff_measure: T, ff_gain: 3,
    master_measure: T, master_gain: 0.5, master_integral_time: 300, setpoint: 400 }, slope)).toEqual({
    measure: T, manipulate: P, gain: expect.closeTo(2e5, 6), rate_limit: expect.closeTo(1e4, 6), feedforward: { measure: T, gain: expect.closeTo(3e5, 6) },
    master: { measure: T, gain: 0.5, integral_time: 300 } });
  expect(request({ measure: T, manipulate: D, second: P, gain: 0.02, low_1: 0, high_1: 1e5, low_2: 1e5, high_2: 2e5, integral_time: 100 }, slope)).toEqual({
    measure: T, gain: 0.02, integral_time: 100, ranges: [
      { manipulate: D, signal_low: 0, signal_high: 0.5, value_low: 0, value_high: 1e5 },
      { manipulate: P, signal_low: 0.5, signal_high: 1, value_low: 1e5, value_high: 2e5 }] });

  const result: AnalysisResult = { ok: true, issues: [], setpoints: [368], columns: { time: { unit: "s", values: [0, 10, 20] },
    output_0: { unit: "K", values: [368, 365, 367] }, manipulated_0: { unit: "Pa", values: [101325, 1e5, 9.9e4] },
    measured_0: { unit: "K", values: [368, 366, 366.5] } },
    metrics: [{ final: q(367, "K"), max_deviation: q(3, "K"), iae: q(25, "K*s"), overshoot: null, settling_time: q(12, "s") }] };
  const calculate = vi.fn(async (..._: unknown[]) => result);
  const simulate = async () => ({ ms: 1, result: { converged: true, issues: [], document: { ...doc, results: {
    converged: true, streams: { S2: { temperature: q(368, "K") } }, units: {} } } } });
  const csv = await import("@/results/csv");
  const saved = vi.spyOn(csv, "downloadText").mockImplementation(() => undefined);
  renderWithApp(<><RunButton /><AnalysisPage /></>, structuredClone(doc), (): EngineClient => ({ ...fakeEngine(), simulate, calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Dynamic flowsheet" }));
  const run = screen.getByRole("button", { name: "Run" });
  await waitFor(() => expect(run).toBeEnabled());
  fireEvent.click(run);
  const choose = (name: string, value: string) => fireEvent.change(screen.getByRole("combobox", { name }), { target: { value } });
  await waitFor(() => expect(screen.getAllByRole("option", { name: "S2 · Temperature" }).length).toBeGreaterThan(0));
  choose("In stream", "S1");
  choose("Input", "stream|S1|temperature");
  choose("Result", "stream|S2|temperature");
  fireEvent.click(screen.getByRole("button", { name: "Controller" }));
  choose("Keep this result", "stream|S2|temperature");
  choose("By changing this input", `unit|${doc.units.find((u) => u.type === "flash")!.id}|pressure`);
  const lag = screen.getByRole("textbox", { name: /Sensor time constant/ });
  fireEvent.change(lag, { target: { value: "30" } });
  fireEvent.blur(lag);
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  const table = await screen.findByRole("region", { name: "Response" });
  expect(table).toHaveTextContent("Settling time");
  expect((calculate.mock.calls[0][2] as { controllers: object[] }).controllers[0]).toMatchObject({ measurement_time: 30 });
  fireEvent.click(screen.getByRole("button", { name: "Export CSV" }));
  const [text, name] = saved.mock.calls[0];
  expect(name).toBe("dynamics.csv");
  expect(text.split("\n")[0]).toContain("Measured");
  expect(text.split("\n")).toHaveLength(4);
});

it("draws the response while it is still being calculated (T239)", async () => {
  let finish!: (r: AnalysisResult) => void;
  let send!: (p: PartialResult) => void;
  const calculate = (_name: unknown, _doc: unknown, _request: unknown, onPartial: typeof send) => { send = onPartial; return new Promise<AnalysisResult>((resolve) => { finish = resolve; }); };
  const simulate = async () => ({ ms: 1, result: { converged: true, issues: [], document: { ...doc, results: { converged: true, streams: { S2: { temperature: q(368, "K") } }, units: {} } } } });
  renderWithApp(<><RunButton /><AnalysisPage /></>, structuredClone(doc), (): EngineClient => ({ ...fakeEngine(), simulate, calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Dynamic flowsheet" }));
  const run = screen.getByRole("button", { name: "Run" });
  await waitFor(() => expect(run).toBeEnabled());
  fireEvent.click(run);
  const choose = (name: string, value: string) => fireEvent.change(screen.getByRole("combobox", { name }), { target: { value } });
  await waitFor(() => expect(screen.getAllByRole("option", { name: "S2 · Temperature" }).length).toBeGreaterThan(0));
  choose("In stream", "S1");
  choose("Input", "stream|S1|temperature");
  choose("Result", "stream|S2|temperature");
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  const part = (step: number, time: number[], values: number[]): PartialResult => ({ step, steps: 150, columns: { time: { unit: "s", values: time }, output_0: { unit: "K", values } } });
  await act(async () => { send(part(1, [0, 12], [368, 367])); });
  expect(screen.getByText("Step 1 of 150")).toBeInTheDocument();
  await act(async () => { send(part(3, [24, 36], [366, 365])); });
  expect(screen.getByText("Step 3 of 150")).toBeInTheDocument();
  const chart = screen.getByRole("img", { name: "S2 · Temperature" });
  expect(chart.querySelector("polyline")!.getAttribute("points")!.split(" ")).toHaveLength(4);
  expect(screen.queryByRole("button", { name: /CSV/ })).toBeNull();
  expect(button).toBeDisabled();
  await act(async () => { finish({ ok: true, issues: [], columns: { time: { unit: "s", values: [0, 1800] }, output_0: { unit: "K", values: [368, 360] } } }); });
  expect(screen.queryByText(/^Step \d/)).toBeNull();
  expect(screen.getByRole("button", { name: /CSV/ })).toBeInTheDocument();
});
