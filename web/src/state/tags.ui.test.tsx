import { describe, expect, it } from "vitest";
import { fireEvent, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AnalysisPage } from "@/analysis/AnalysisPage";
import { SidePanel } from "@/flowsheet/SidePanel";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useSelection } from "@/state/SelectionProvider";
import { renderWithApp } from "@/test/render";

const doc: Flowsheet = {
  ...emptyFlowsheet("t"),
  components: [{ id: "water", name: "water", cas: "7732-18-5" }],
  units: [{ id: "FEED-1", type: "feed" }, { id: "H-1", type: "heater" }, { id: "H-7", type: "heater" }, { id: "PROD-1", type: "product" }],
  streams: [{ id: "S1", from: { unit: "FEED-1", port: "out" }, to: { unit: "H-1", port: "in" } },
    { id: "S2", from: { unit: "H-1", port: "out" }, to: { unit: "H-7", port: "in" } },
    { id: "S3", from: { unit: "H-7", port: "out" }, to: { unit: "PROD-1", port: "in" } }],
  layout: { "FEED-1": { x: 0, y: 0 }, "H-1": { x: 300, y: 0 }, "H-7": { x: 150, y: 0 }, "PROD-1": { x: 450, y: 0 } },
};

function Probe() {
  const { doc: d } = useFlowsheet();
  const { selection } = useSelection();
  return <pre data-testid="doc">{JSON.stringify({ d, selection })}</pre>;
}
const current = () => JSON.parse(screen.getByTestId("doc").textContent ?? "{}") as { d: Flowsheet; selection: { id: string } };

function Panel() {
  const { selection } = useSelection();
  return <SidePanel selection={selection ?? { kind: "unit", id: "H-1" }} issues={null} onDeleted={() => {}} />;
}

describe("equipment tags (T273)", () => {
  it("renames a unit from its panel and keeps it selected", async () => {
    const user = userEvent.setup();
    renderWithApp(<><Panel /><Probe /></>, structuredClone(doc));
    const tag = screen.getByRole("textbox", { name: "Tag" });
    await user.clear(tag);
    await user.type(tag, "H-7{Enter}");
    expect(screen.getByRole("alert")).toHaveTextContent("Another unit already has this tag.");
    await user.clear(tag);
    await user.type(tag, "E-101{Enter}");
    const { d, selection } = current();
    expect(d.units.map((u) => u.id)).toEqual(["FEED-1", "E-101", "H-7", "PROD-1"]);
    expect(d.streams[0].to.unit).toBe("E-101");
    expect(selection.id).toBe("E-101");
  });

  it("previews and applies a renumbering in drawing order", async () => {
    renderWithApp(<><AnalysisPage /><Probe /></>, structuredClone(doc));
    fireEvent.click(screen.getByRole("button", { name: "Equipment tags" }));
    const start = screen.getByRole("textbox", { name: "First number" });
    fireEvent.change(start, { target: { value: "101" } });
    fireEvent.blur(start);
    const preview = await screen.findByRole("region", { name: "New tags" });
    expect(preview).toHaveTextContent("H-7H-101");
    expect(preview).not.toHaveTextContent("FEED-1");
    fireEvent.click(screen.getByRole("button", { name: "Renumber" }));
    const { d } = current();
    expect(d.units.map((u) => u.id)).toEqual(["FEED-1", "H-102", "H-101", "PROD-1"]);
    expect(d.streams.map((s) => [s.from.unit, s.to.unit])).toEqual([["FEED-1", "H-102"], ["H-102", "H-101"], ["H-101", "PROD-1"]]);
    expect(Object.keys(d.layout!)).toContain("H-101");
    expect(screen.getByText("Every unit already has its tag.")).toBeInTheDocument();
  });
});
