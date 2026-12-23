import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import { RunButton } from "@/results/RunButton";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";

const doc = EXAMPLES.find((e) => e.file === "toluene-cooler-shell-and-tube.opd.json")!.doc;
const q = (value: number, unit = "1") => ({ value, unit });

it("sizes a plate exchanger for the solved exchanger and shows both sides (T209)", async () => {
  const side = (velocity: number, drop: number) => ({ channels: q(10), mass_flow: q(9.2, "kg/s"), velocity: q(velocity, "m/s"), reynolds: q(9023),
    coefficient: q(4157, "W/m2/K"), port_velocity: q(1.43, "m/s"), channel_pressure_drop: q(drop - 1000, "Pa"), port_pressure_drop: q(1000, "Pa"), pressure_drop: q(drop, "Pa") });
  const result: AnalysisResult = { ok: true, issues: [], values: { plates: q(21), area: q(17.02, "m2"), u_overall: q(2907, "W/m2/K"), duty: q(7.99e5, "W"),
    overdesign: q(1.26), mean_temperature_difference: q(36.6, "K"), minimum_approach: q(21.9, "K"), hydraulic_diameter: q(0.005, "m") },
    sides: { hot: side(0.751, 57010), cold: side(0.845, 89828) } };
  const calculate = vi.fn(async (..._: unknown[]) => result);
  const simulate = async () => ({ ms: 1, result: { converged: true, issues: [], document: { ...doc, results: { converged: true, streams: {}, units: { "E-101": { duty: q(7.99e5, "W") } } } } } });
  renderWithApp(<><RunButton /><AnalysisPage /></>, structuredClone(doc), (): EngineClient => ({ ...fakeEngine(), simulate, calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Plate heat exchanger" }));
  expect(screen.getByText("Run the flowsheet first.")).toBeInTheDocument();
  const run = screen.getByRole("button", { name: "Run" });
  await waitFor(() => expect(run).toBeEnabled());
  fireEvent.click(run);
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(button).toBeEnabled());
  expect(screen.getByRole("combobox", { name: "Exchanger" })).toHaveValue("E-101");
  const angle = screen.getByRole("textbox", { name: /Chevron angle/ });
  fireEvent.change(angle, { target: { value: "60" } });
  fireEvent.blur(angle);
  fireEvent.click(button);
  const sides = await screen.findByRole("region", { name: "Hot and cold side" });
  const row = within(sides).getByRole("row", { name: /Channel velocity/ });
  expect(row).toHaveTextContent("0.751");
  expect(screen.getByText("Plates").nextElementSibling).toHaveTextContent("21");
  const request = calculate.mock.calls[0][2] as Record<string, unknown>;
  expect(calculate.mock.calls[0][0]).toBe("plate_exchanger");
  expect(request).toMatchObject({ unit: "E-101", chevron_angle: 60, max_pressure_drop: 1e5 });
  expect(request).not.toHaveProperty("plates");
});
