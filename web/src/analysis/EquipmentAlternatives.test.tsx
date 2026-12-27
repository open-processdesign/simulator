import { fireEvent, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { EXAMPLES } from "@/examples";
import { fakeEngine, renderWithApp } from "@/test/render";
import { EquipmentAlternatives } from "./EquipmentAlternatives";

const open = vi.hoisted(() => vi.fn());
vi.mock("@/state/Documents", () => ({ useDocuments: () => ({ open }) }));

it("opens only the selected alternative as a separate editable document", async () => {
  const doc = structuredClone(EXAMPLES.find(e => e.file === "flash-drum.opd.json")!.doc);
  doc.units[1].type = "valve";
  const unit = doc.units[1].id;
  const other = structuredClone(doc);
  other.units[1].type = "expander";
  const calculate = vi.fn(async () => ({ ok: true, issues: [], cases: [doc, other].map((document, i) =>
    ({ document, equipment: { [unit]: {} }, missing: i ? [] : [unit], extrapolated: false })) }));
  renderWithApp(<EquipmentAlternatives />, doc, () => ({ ...fakeEngine(), calculate }) as never);
  fireEvent.click(screen.getByText("Compare equipment alternatives"));
  fireEvent.change(screen.getByLabelText("Equipment"), { target: { value: unit } });
  fireEvent.change(screen.getByLabelText(/Isentropic efficiency/), { target: { value: "0.8" } });
  const compare = screen.getByRole("button", { name: "Compare on the same service" });
  await waitFor(() => expect(compare).toBeEnabled());
  fireEvent.click(compare);
  await screen.findByText(/No cost correlation result/);
  expect(open).not.toHaveBeenCalled();
  fireEvent.click(screen.getAllByText("Open editable copy")[1]);
  expect(open).toHaveBeenCalledWith([other]);
  expect(open.mock.calls[0][0][0]).not.toBe(other);
  expect(doc.units[1].type).toBe("valve");
});
