import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import { RunButton } from "@/results/RunButton";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";
import { parseMap } from "./CompressorMap";

const flash = EXAMPLES.find((e) => e.file === "flash-drum.opd.json")!.doc;
const q = (value: number, unit = "1") => ({ value, unit });

it("groups the rows by speed and names a bad row", () => {
  expect(parseMap("9000 7200;50;78,5\n\n10000\t3600\t60\t80\n9000 3600 55 70", (v) => v / 3600)).toEqual({ row: null, lines: [
    { speed: 9000, points: [{ flow: 2, head: 50000, efficiency: 0.785 }, { flow: 1, head: 55000, efficiency: 0.7 }] },
    { speed: 10000, points: [{ flow: 1, head: 60000, efficiency: 0.8 }] }] });
  expect(parseMap("9000 1 50 78\n9000 1 50", (v) => v).row).toBe(2);
});

it("sends the map with its reference gas and shows the operating point and limits (T202, T203)", async () => {
  const curve = { speed: [8000, 11000], flow: [1.6, 2.2], head: [33000, 63000] };
  const result: AnalysisResult = { ok: true, issues: [], values: { speed: q(10000), flow: q(3, "m3/s"), machine_flow: q(3, "m3/s"), head: q(45000, "J/kg"), efficiency: q(0.8),
    discharge_pressure: q(3.4e5, "Pa"), pressure_ratio: q(1.7), discharge_temperature: q(355, "K"), power: q(3.3e5, "W"), surge_flow: q(2, "m3/s"), choke_flow: q(3.8, "m3/s"),
    surge_margin: q(0.5), choke_margin: q(0.21), corrected_speed: q(9500), corrected_flow: q(2.9, "m3/s") },
    compressor_map: { lines: [{ speed: 10000, flow: [2, 3, 3.8], head: [52000, 45000, 28000], efficiency: [0.72, 0.8, 0.68] }], surge: curve, choke: curve } };
  const calculate = vi.fn(async (..._: unknown[]) => result);
  const simulate = async () => ({ ms: 1, result: { converged: true, issues: [], document: { ...flash, results: { converged: true, streams: {}, units: {} } } } });
  renderWithApp(<><RunButton /><AnalysisPage /></>, structuredClone(flash), (): EngineClient => ({ ...fakeEngine(), simulate, calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Compressor map" }));
  const run = screen.getByRole("button", { name: "Run" });
  await waitFor(() => expect(run).toBeEnabled());
  fireEvent.click(run);
  const type = (label: RegExp, value: string) => { const field = screen.getByLabelText(label); fireEvent.change(field, { target: { value } }); fireEvent.blur(field); };
  type(/^Molar mass/, "0.028");
  type(/^Inlet temperature/, "298.15");
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  expect(await screen.findByText("Flow above surge [%]")).toBeInTheDocument();
  expect(screen.getByText("Corrected speed [rpm]")).toBeInTheDocument();
  expect(screen.getByRole("img", { name: "Performance map" })).toBeInTheDocument();
  const sent = calculate.mock.calls[0][2] as { type: string; speed: number; lines: { speed: number; points: { flow: number; head: number }[] }[]; reference: Record<string, number> };
  expect(sent).toMatchObject({ type: "rate", speed: 10000 });
  expect(sent.reference.molar_mass).toBeCloseTo(0.028, 9);
  expect(sent.reference.temperature).toBeCloseTo(298.15, 9);
  expect(sent.lines.map((l) => l.speed)).toEqual([8000, 9000, 10000, 11000]);
  expect(sent.lines[2].points[0].flow).toBeCloseTo(2, 4);
  expect(sent.lines[2].points[0].head).toBeCloseTo(52000, 6);
});
