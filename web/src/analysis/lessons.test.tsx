import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import type { Flowsheet } from "@/opd/types";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";
import { applyChange, LESSONS } from "./lessonFiles";

it("every lesson changes an input that its example has", () => {
  expect(LESSONS.map((l) => l.order)).toEqual(LESSONS.map((_, k) => k + 1));
  for (const lesson of LESSONS) {
    const { doc } = EXAMPLES.find((e) => e.file === lesson.example)!;
    for (const { change } of lesson.steps) expect(applyChange(doc, change)).not.toEqual(doc);
  }
});

it("asks for a prediction, then compares two runs of the example", async () => {
  const lesson = LESSONS[0], step = lesson.steps[0];
  const simulate = vi.fn(async (sent: unknown) => {
    const value = (sent as Flowsheet).units.find((u) => u.id === step.change.id)!.specs![step.change.name].value === step.change.value ? 0.75 : 0.25;
    return { ms: 1, result: { converged: true, issues: [], document: { results: { streams: {}, units: { [step.watch.id]: { [step.watch.name]: { value, unit: "1" } } } } } } };
  });
  renderWithApp(<AnalysisPage />, undefined, (): EngineClient => ({ ...fakeEngine(), simulate }) as never);
  fireEvent.click(screen.getByRole("button", { name: "Lessons" }));
  const check = screen.getByRole("button", { name: "Check" });
  expect(check).toBeDisabled();
  fireEvent.click(screen.getByRole("radio", { name: step.answer === "increase" ? "It increases" : "It decreases" }));
  await waitFor(() => expect(check).toBeEnabled());
  fireEvent.click(check);
  expect(await screen.findByText("Your prediction was right")).toBeInTheDocument();
  expect(screen.getByText("0.25")).toBeInTheDocument();
  expect(screen.getByText("0.75")).toBeInTheDocument();
  expect(screen.getByText(step.explain.en)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Next step" }));
  expect(screen.getByText(lesson.steps[1].question.en)).toBeInTheDocument();
  expect(check).toBeDisabled();
});
