import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { EngineClient } from "@/engine/client";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";
import { PROBLEMS } from "./lessonFiles";

it("shows the solution by hand beside the result of the program", async () => {
  expect(PROBLEMS.map((p) => p.order)).toEqual([1, 2, 3, 4, 5, 6]);
  const problem = PROBLEMS.find((p) => p.id === "exchanger")!;
  const results = { streams: {}, units: { "E-1": { duty: { value: 1.3e6 }, cold_outlet_temperature: { value: 313.2 }, lmtd: { value: 44.8 }, ua: { value: 28000 } } } };
  const simulate = vi.fn(async () => ({ ms: 1, result: { converged: true, issues: [], document: { results } } }));
  renderWithApp(<AnalysisPage />, undefined, (): EngineClient => ({ ...fakeEngine(), simulate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Worked problems" }));
  fireEvent.change(screen.getByLabelText("Problem"), { target: { value: problem.id } });
  expect(screen.getByText(problem.statement.en)).toBeInTheDocument();
  expect(screen.queryByText(problem.steps[0].equation)).toBeNull();
  const show = screen.getByRole("button", { name: "Show the solution" });
  await waitFor(() => expect(show).toBeEnabled());
  fireEvent.click(show);
  expect(await screen.findByText(problem.steps[0].equation)).toBeInTheDocument();
  expect(simulate).toHaveBeenCalledWith(problem.flowsheet);
  expect(screen.getByText("1,257,000 W")).toBeInTheDocument();
  expect(screen.getByText("1,300,000 W")).toBeInTheDocument();
  expect(screen.getByText(problem.note.en)).toBeInTheDocument();
});
