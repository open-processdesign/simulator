import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { AnalysisResult } from "@/engine/bootstrap";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";

const loop = EXAMPLES.find((e) => e.file === "hda-recycle-loop.opd.json")!.doc;
const q = (value: number, unit = "1") => ({ value, unit });
const variable = { kind: "unit" as const, id: "SP-1", field: "split_out1" }, observe = { kind: "stream" as const, id: "S9", field: "molar_flow" };

it("solves loops and targets together and shows the input found (T286A, T289)", async () => {
  const doc = { ...structuredClone(loop), study: { adjust: [{ variable, observe, target: q(80, "mol/s"), lower: 0.05, upper: 0.9 }] } };
  const result: AnalysisResult = { ok: true, issues: [], values: { iterations: q(5), unknowns: q(7), nonzeros: q(32), unit_evaluations: q(120), residual: q(1e-11), gap: q(1e-10) },
    simultaneous: { method: "homotopy", history: [{ iteration: 0, residual: 0.9, homotopy: 0.25 }, { iteration: 5, residual: 1e-11, homotopy: 1 }],
      adjusted: [{ variable, observe, value: q(0.3815), start: 0.1, observed: q(80, "mol/s"), target: 80 }] } };
  const calculate = vi.fn(async (..._: unknown[]) => result);
  renderWithApp(<AnalysisPage />, doc as never, (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Simultaneous solution" }));
  expect(screen.getByText(/by changing/)).toHaveTextContent("S9");
  fireEvent.change(screen.getByLabelText("Method"), { target: { value: "homotopy" } });
  fireEvent.change(screen.getByLabelText("Unknowns of the system"), { target: { value: "streams" } });
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  expect(await screen.findByText("Solved with homotopy and confirmed by the normal run.")).toBeInTheDocument();
  expect(screen.getByText("0.3815")).toBeInTheDocument();
  expect(screen.getByRole("img", { name: "Convergence" })).toBeInTheDocument();
  expect(calculate.mock.calls[0][0]).toBe("simultaneous");
  expect(calculate.mock.calls[0][2]).toEqual({ method: "homotopy", unknowns: "streams" });
});

it("lists every steady state that the search found (T517)", async () => {
  const state = (T: number) => ({ hottest: "S5", temperature: q(T, "K"), streams: { S11: { temperature: q(T - 100, "K"), pressure: q(1e5, "Pa"), molar_flow: q(1.5, "mol/s") } }, inputs: [] });
  const result: AnalysisResult = { ok: true, issues: [], values: {}, simultaneous: { method: "newton", history: [], adjusted: [], states: [state(350), state(700)] } };
  const calculate = vi.fn(async (..._: unknown[]) => result);
  renderWithApp(<AnalysisPage />, structuredClone(loop), (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Simultaneous solution" }));
  fireEvent.click(screen.getByLabelText("Also look for other steady states"));
  const button = screen.getByRole("button", { name: "Calculate" });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  expect(await screen.findByText("Steady states")).toBeInTheDocument();
  expect(screen.getByText(/recycle stream S11/)).toBeInTheDocument();
  expect(calculate.mock.calls[0][2]).toEqual({ method: "auto", search: true });
});
