import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { fakeEngine, renderWithApp } from "@/test/render";
import { EXAMPLES } from "@/examples";
import { StudyBudget } from "./StudyBudget";

it("stops after the pending solve and continues for the selected budget", async () => {
  const doc = structuredClone(EXAMPLES[0].doc);
  let finish!: () => void;
  const calculate = vi.fn(async (_name, _doc, { offset }) => {
    if (!offset) await new Promise<void>(resolve => { finish = resolve; });
    return { ok: true, issues: [], paused: true, solves: offset + 1 };
  });
  renderWithApp(<StudyBudget mode="optimize" doc={doc} request={{}} />, doc,
    () => ({ ...fakeEngine(), calculate }) as never);
  const button = (name: string) => screen.getByRole("button", { name });
  await waitFor(() => expect(button("Run a preview")).toBeEnabled());
  fireEvent.change(screen.getByLabelText("Starts (1–32)"), { target: { value: "3" } });
  fireEvent.change(screen.getByLabelText("Random seed"), { target: { value: "42" } });
  fireEvent.click(button("Run a preview"));
  fireEvent.click(button("Stop after this solve"));
  finish();
  await screen.findByText("Solves 1 Paused");
  fireEvent.change(screen.getByLabelText("Solves per run"), { target: { value: "2" } });
  fireEvent.click(button("Continue"));
  await screen.findByText("Solves 3 Paused");
  expect(calculate.mock.calls.map(call => call[2].offset)).toEqual([0, 1, 2]);
  for (const call of calculate.mock.calls) expect(call[2].request).toMatchObject({ starts: 3, seed: 42 });
});

it("distinguishes a budget stop from a failed repeat", async () => {
  const doc = structuredClone(EXAMPLES[0].doc);
  const calculate = vi.fn(async (_name, _doc, { offset }) => offset === 0
    ? { ok: true, issues: [], paused: true, solves: 1, best: [{ value: 2, unit: "W" }] }
    : { ok: false, issues: [], paused: false, solves: 2, reason: "not_reproduced" });
  renderWithApp(<StudyBudget mode="optimize" doc={doc} request={{}} />, doc,
    () => ({ ...fakeEngine(), calculate }) as never);
  const start = screen.getByRole("button", { name: "Run a preview" });
  await waitFor(() => expect(start).toBeEnabled());
  fireEvent.change(screen.getByLabelText("Solves per run"), { target: { value: "1" } });
  fireEvent.click(start);
  await screen.findByText(/Solve budget reached/);
  expect(screen.getByText(/Trial only/)).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "Continue" }));
  expect(await screen.findByRole("alert")).toHaveTextContent(/candidate was rejected/);
  expect(screen.queryByText(/2.00000 W/)).toBeNull();
});
