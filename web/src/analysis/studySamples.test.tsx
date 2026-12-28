import { fireEvent, screen, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { EXAMPLES } from "@/examples";
import { fakeEngine, renderWithApp } from "@/test/render";
import { Optimiser } from "./StudyTools";

it("announces all nominal and sampled solves before starting", async () => {
  const doc = structuredClone(EXAMPLES.find(e => e.file === "flash-drum.opd.json")!.doc);
  doc.study = { optimize: { goal: "minimize", objective: { kind: "stream", id: "S2", field: "temperature" },
    variables: [{ variable: { kind: "stream", id: "S1", field: "temperature" }, lower: 330, upper: 350 }] } };
  const calculate = vi.fn();
  renderWithApp(<Optimiser />, doc, () => ({ ...fakeEngine(), calculate }));
  const summary = screen.getByText("Optimise under uncertainty");
  fireEvent.click(summary);
  const scope = within(summary.parentElement!);
  const input = scope.getByRole("combobox", { name: "Input" });
  expect(input.querySelector('option[value="stream|S1|temperature"]')).toBeNull();
  fireEvent.change(input, { target: { value: "stream|S1|pressure" } });
  for (const [label, value] of [["Lower limit", "100"], ["Upper limit", "200"]]) {
    const field = scope.getByLabelText(label);
    fireEvent.change(field, { target: { value } });
    fireEvent.blur(field);
  }
  expect(await scope.findByText(/Planned solves including nominal cases · 33/)).toBeVisible();
  expect(calculate).not.toHaveBeenCalled();
});
