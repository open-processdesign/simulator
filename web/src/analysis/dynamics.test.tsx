import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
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
