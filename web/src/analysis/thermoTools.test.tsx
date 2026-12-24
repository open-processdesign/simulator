import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { EngineClient } from "@/engine/client";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";
import { readPairs } from "./ThermoTools";

const doc: Flowsheet = { ...emptyFlowsheet("t"), components: [{ id: "a", name: "Alpha" }, { id: "b", name: "Beta" }], thermo: { ...emptyFlowsheet("t").thermo, package: "PR" } };
async function start(title: string, answer: object, before?: () => void) {
  const calculate = vi.fn(async (..._: unknown[]) => ({ ok: true, issues: [], ...answer }));
  renderWithApp(<AnalysisPage />, doc, (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: title }));
  before?.();
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  await waitFor(() => expect(calculate).toHaveBeenCalled());
  return calculate.mock.calls[0][2] as Record<string, unknown>;
}
const type = (label: string, value: string) => {
  const input = screen.getByLabelText(label);
  fireEvent.change(input, { target: { value } });
  fireEvent.blur(input);
};
const curve = (T: number[], x: number[]) => ({ temperature: { values: T }, x: { values: x } });
const melting = { tm: { value: 353, source: "input" }, hfus: { value: 19000, source: "engine: data" } };

it("draws the eutectic diagram with entered melting data (T194)", async () => {
  const sent = await start("Solid–liquid equilibrium", { activity_model: "IDEAL", fusion: { a: melting }, eutectic: { temperature: 269.5, mole_fractions: [0.134, 0.866] },
    branches: { a: curve([269.5, 353], [0.134, 1]), b: curve([269.5, 278], [0.134, 0]) } }, () => type("Melting point, Alpha", "353"));
  expect(sent).toMatchObject({ type: "eutectic", components: ["a", "b"], activity: "document", fusion: { a: { tm: 353 } } });
  expect(sent).not.toHaveProperty("t_max");
  expect(await screen.findByRole("img", { name: "Eutectic diagram" })).toBeInTheDocument();
  expect(screen.getByRole("region", { name: "Melting data" })).toHaveTextContent("Alphaentered, data bank");
});

it("draws the quality lines and the critical points of a pair (T196)", async () => {
  const points = [{ temperature: 200, pressure: 1e5 }, { temperature: 300, pressure: 4e6 }];
  const sent = await start("Quality lines", { lines: [0, 0.5, 1].map((quality) => ({ quality, points })), critical_locus: [{ points: points.map((p) => ({ ...p, mole_fraction: 0 })) }] });
  expect(sent).toEqual({ mole_fractions: { a: 0.5, b: 0.5 }, qualities: [0, 0.25, 0.5, 0.75, 1], critical_locus: true });
  expect((await screen.findAllByText("Critical points")).length).toBeGreaterThan(0);
});

it("scales the composition of a natural gas to 1 (T190)", async () => {
  const sent = await start("Natural gas (GERG-2008)", { z: 0.85, molar_density: 3400, molar_mass: 0.018, enthalpy: -900, entropy: -36, cp: 48, cv: 29, speed_of_sound: 400, joule_thomson: 4.2e-6, isentropic_exponent: 1.4 }, () => type("Methane", "1.9"));
  const composition = sent.composition as Record<string, number>;
  expect(composition.methane).toBeCloseTo(0.95, 12);
  expect(Object.values(composition).reduce((a, b) => a + b, 0)).toBeCloseTo(1, 12);
  expect(await screen.findByText("0.4200")).toBeInTheDocument(); // Joule–Thomson in K/bar
});

it("fits κ₁ to the entered vapour pressures of one component (T189)", async () => {
  const at = (pressure: number, relative_deviation: number) => ({ pressure, relative_deviation });
  const sent = await start("Vapour pressure with PRSV", { compounds: { b: { kappa1: 0.0188, fit: { standard_error: 0.0088, observations: 2 }, saturation: [{ temperature: 231, reference_pressure: 101000, prsv: at(101220, 0.002), pr: at(101490, -0.005) }] } } }, () => {
    fireEvent.change(screen.getByRole("combobox", { name: "Component" }), { target: { value: "b" } });
    expect(screen.getByRole("button", { name: "Calculate" })).toBeDisabled();
    fireEvent.change(screen.getByRole("textbox", { name: /^Vapour pressures/ }), { target: { value: "231 101000\n260; 310600" } });
  });
  expect(sent.compounds).toEqual({ b: { kappa1: 0, fit: true, reference: [{ temperature: 231, pressure: 101000 }, { temperature: 260, pressure: 310600 }] } });
  expect(await screen.findByText(/fitted to 2 points/)).toBeInTheDocument();
  expect(readPairs("1 2\n3")).toEqual({ pairs: [[1, 2]], row: 2 });
});
