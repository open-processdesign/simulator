import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import { RunButton } from "@/results/RunButton";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";

const doc = EXAMPLES.find((e) => e.file === "hda-recycle-loop.opd.json")!.doc;
const q = (value: number, unit = "1") => ({ value, unit });

it("fills measurements from the run, sends them and flags suspects (T292)", async () => {
  const result: AnalysisResult = { ok: true, issues: [], values: { global_test: q(9.1), degrees_of_freedom: q(4), p_value: q(0.06), critical_z: q(1.96) },
    reconciliation: { measured: [{ kind: "stream", id: "S1", measured: q(1, "kg/s"), sigma: q(0.02, "kg/s"), reconciled: q(0.98, "kg/s"), adjustment: q(-0.02, "kg/s"),
      reconciled_sigma: q(0.01, "kg/s"), z: q(2.5), redundant: true, suspect: true }],
    unmeasured: [{ kind: "unit", id: "H-1", estimate: q(1e6, "W"), observable: true }] } };
  const calculate = vi.fn(async (..._: unknown[]) => result);
  const streams = Object.fromEntries(doc.streams.map((s, k) => [s.id, { mass_flow: q(k + 1, "kg/s") }]));
  const simulate = async () => ({ ms: 1, result: { converged: true, issues: [], document: { ...doc, results: { converged: true, streams, units: {} } } } });
  renderWithApp(<><RunButton /><AnalysisPage /></>, structuredClone(doc), (): EngineClient => ({ ...fakeEngine(), simulate, calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Data reconciliation" }));
  const run = screen.getByRole("button", { name: "Run" });
  await waitFor(() => expect(run).toBeEnabled());
  fireEvent.click(run);
  const fill = screen.getByRole("button", { name: "Use the run's flows" });
  await waitFor(() => expect(fill).toBeEnabled());
  fireEvent.click(fill);
  const type = (label: string, value: string) => { fireEvent.change(screen.getByLabelText(label), { target: { value } }); fireEvent.blur(screen.getByLabelText(label)); };
  type("S2 value", "");
  type("S3 value", "2,25"); // decimal comma
  type("S3 standard deviation", ""); // takes the default 2 %
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  expect(await screen.findByRole("region", { name: "Measurements" })).toHaveTextContent("Suspect (gross error?)");
  expect(screen.getByRole("region", { name: "Unmeasured flows and duties" })).toHaveTextContent("H-1");
  const sent = calculate.mock.calls[0][2] as { measurements: Record<string, { value: number; sigma: number }>; energy: boolean };
  expect(sent.energy).toBe(true);
  expect(sent.measurements.S1).toEqual({ value: 1, sigma: 0.02 });
  expect(sent.measurements.S3.value).toBeCloseTo(2.25, 9);
  expect(sent.measurements.S3.sigma).toBeCloseTo(0.02 * 2.25, 9);
  expect(sent.measurements).not.toHaveProperty("S2");
  expect(Object.keys(sent.measurements)).toHaveLength(doc.streams.length - 1);
});
