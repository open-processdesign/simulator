import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { EngineClient } from "@/engine/client";
import { EXAMPLES } from "@/examples";
import { dropLostRatings, isoToday, rankMatrix, reportRequest, riskClass, type HazopRow, type SafetyRecord } from "@/safety/record";
import { safetyHtml } from "@/safety/print";
import { runInput } from "@/state/RunProvider";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { fakeEngine, renderWithApp } from "@/test/render";
import { AnalysisPage } from "./AnalysisPage";

const flash = EXAMPLES.find((e) => e.file === "flash-drum.opd.json")!.doc;
const drum = flash.units.find((u) => u.type === "flash")!.id;
const row = (over: Partial<HazopRow> = {}): HazopRow => ({
  id: `unit:${drum}:pressure:more`, node: { kind: "unit", id: drum }, parameter: "pressure", guide_word: "more", causes: "", consequences: "", safeguards: "",
  status: "open", reviewer: "", review_date: null, actions: [], risk_rating: null, ...over,
});

let saved: SafetyRecord | undefined;
function Spy() {
  saved = useFlowsheet().doc.safety;
  return null;
}

function open(tool: string, answer: (name: string, doc: unknown, request: unknown) => unknown, safety?: SafetyRecord) {
  const calculate = vi.fn(async (name: string, doc: unknown, request: unknown) => answer(name, doc, request));
  renderWithApp(<><Spy /><AnalysisPage /></>, structuredClone({ ...flash, safety }), (): EngineClient => ({ ...fakeEngine(), calculate }) as never);
  fireEvent.click(screen.getByRole("button", { name: tool }));
  return calculate;
}
afterEach(() => { saved = undefined; });

const checked = { ok: true, issues: [], findings: [], summary: { as_of: "", rows_by_status: { open: 1, reviewed: 0, closed: 0 }, open_actions: [], overdue_actions: [], nodes_without_rows: [], review_complete: false } };

describe("safety record (T264–T270)", () => {
  it("builds the engine's example matrix and drops ratings of a smaller one", () => {
    const m = rankMatrix(5, 5, 3);
    expect(m.cells).toEqual([["C1", "C1", "C1", "C2", "C2"], ["C1", "C1", "C2", "C2", "C2"], ["C1", "C2", "C2", "C2", "C3"], ["C2", "C2", "C2", "C3", "C3"], ["C2", "C2", "C3", "C3", "C3"]]);
    expect(riskClass(m, { severity: "S5", likelihood: "L3" })?.label).toBe("C3");
    const rated = row({ risk_rating: { before: { severity: "S5", likelihood: "L3" }, after: { severity: "S1", likelihood: "L1" } } });
    expect(dropLostRatings([rated], rankMatrix(3, 3, 3, m))[0].risk_rating).toEqual({ before: null, after: { severity: "S1", likelihood: "L1" } });
  });

  it("does not make the results out of date and leaves empty parts out of the report", () => {
    expect(runInput({ ...flash, safety: { hazop: { rows: [row()] } } })).toBe(runInput(flash));
    expect(reportRequest(flash, "2026-12-23")).toEqual({ assumptions: [], documents: [], reviewers: [], approver: { name: "", date: null } });
    expect(reportRequest({ ...flash, safety: { hazop: { rows: [row()] } } }, "2026-12-23")).toMatchObject({ hazop: { as_of: "2026-12-23" } });
  });

  it("adds the prompts of a unit once, stores what is entered and checks it", async () => {
    const calculate = open("HAZOP worksheet", (name) => (name === "hazop_template" ? { ok: true, issues: [], rows: [row(), row({ id: "x", guide_word: "less" })] } : checked), { hazop: { rows: [row({ causes: "blocked outlet" })] } });
    fireEvent.change(screen.getByLabelText("Unit or stream"), { target: { value: `unit:${drum}` } });
    const add = screen.getByRole("button", { name: "Add the usual deviations" });
    await waitFor(() => expect(add).toBeEnabled());
    fireEvent.click(add);
    await waitFor(() => expect(saved?.hazop?.rows).toHaveLength(2));
    expect(saved!.hazop!.rows[0].causes).toBe("blocked outlet");

    fireEvent.click(screen.getByRole("button", { name: /Pressure: less/ }));
    const causes = screen.getByLabelText("Causes");
    fireEvent.change(causes, { target: { value: "pump stops" } });
    fireEvent.blur(causes);
    fireEvent.change(screen.getByLabelText("New action"), { target: { value: "Add a low alarm" } });
    expect(screen.getByRole("button", { name: "Add action" })).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Responsible"), { target: { value: "Ada" } });
    fireEvent.change(screen.getByLabelText("Due date"), { target: { value: "2027-01-15" } });
    fireEvent.click(screen.getByRole("button", { name: "Add action" }));
    fireEvent.change(screen.getByLabelText("Status"), { target: { value: "reviewed" } });
    expect(saved!.hazop!.rows[1]).toMatchObject({ causes: "pump stops", status: "reviewed", review_date: isoToday(),
      actions: [{ id: "A-1", text: "Add a low alarm", responsible: "Ada", due_date: "2027-01-15", status: "open" }] });
    fireEvent.click(screen.getByLabelText("Done"));
    expect(saved!.hazop!.rows[1].actions[0]).toMatchObject({ status: "done", completion_date: isoToday() });
    await waitFor(() => expect(calculate.mock.calls.some(([n, , r]) => n === "hazop" && (r as { as_of: string }).as_of === isoToday())).toBe(true));
  });

  it("rates a row only when both coordinates are chosen", async () => {
    open("HAZOP worksheet", () => checked, { hazop: { rows: [row()] } });
    fireEvent.change(screen.getByLabelText("Unit or stream"), { target: { value: `unit:${drum}` } });
    fireEvent.click(screen.getByRole("button", { name: "Use a risk matrix" }));
    expect(screen.getByText(/example matrix/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Pressure: more/ }));
    const before = within(screen.getByRole("group", { name: "Risk before the actions" }));
    fireEvent.change(before.getByLabelText("Severity"), { target: { value: "S5" } });
    expect(saved!.hazop!.rows[0].risk_rating).toBeNull();
    fireEvent.change(before.getByLabelText("Likelihood"), { target: { value: "L5" } });
    expect(saved!.hazop!.rows[0].risk_rating).toEqual({ before: { severity: "S5", likelihood: "L5" } });
    expect(before.getByText("C3")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Edit matrix" }));
    fireEvent.change(screen.getByLabelText("S1 × L1"), { target: { value: "C2" } });
    expect(saved!.hazop!.risk_matrix!.cells[0][0]).toBe("C2");
    expect(saved!.hazop!.risk_matrix!.example).toBeUndefined();
  });

  it("enters limits in the user's units and shows the state of the engine", async () => {
    open("Limits and alarms", (_n, _d, request) => ({ ok: true, issues: [], findings: [{ check: "missing_operator_action", row_index: 0, field: "high" }], priority_counts: { total: { by_priority: {}, unassigned: 1 } },
      rows: (request as { rows: object[] }).rows.map((r, k) => ({ row_index: k, ...r, value: 400, state: "H", margins: {} })) }));
    fireEvent.change(screen.getByLabelText("Unit or stream"), { target: { value: `stream:${flash.streams[0].id}` } });
    fireEvent.click(screen.getByRole("button", { name: "Add limits" }));
    const high = screen.getByLabelText("High alarm");
    fireEvent.change(high, { target: { value: "380" } });
    fireEvent.blur(high);
    expect(saved!.alarms!.rows[0]).toEqual({ node: { kind: "stream", id: flash.streams[0].id }, variable: "temperature", unit: "K", limits: { high: { value: 380 } } });
    expect(await screen.findByText(/High alarm: say what the operator does/)).toBeInTheDocument();
    const band = screen.getByLabelText("Deadband");
    fireEvent.change(band, { target: { value: "2" } });
    fireEvent.blur(band);
    expect(saved!.alarms!.rows[0].limits.high).toEqual({ value: 380, deadband: 2 });
  });

  it("shows the status of the report and escapes the printed text", async () => {
    const none = { status: "not_supplied", reasons: ["not_supplied"] };
    open("Safety report", () => ({ ok: true, issues: [], status: "incomplete", reasons: ["incomplete_sections"], items: [{ source: "hazop", kind: "open_action", overdue: true, row_index: 0, action_id: "A-1", due_date: "2026-01-01" }],
      sections: { hazop: { status: "incomplete", reasons: ["rows_open"] }, risk_matrix: none, alarms: none, safety: none } }),
    { hazop: { rows: [row({ actions: [{ id: "A-1", text: "Check valve", responsible: "Ada", due_date: "2026-01-01", status: "open" }] })] } });
    expect(await screen.findByText("Some rows are not reviewed.")).toBeInTheDocument();
    expect(screen.getByText(new RegExp(`Overdue. ${drum}, Pressure: more: Check valve \\(Ada`))).toBeInTheDocument();
    const notes = screen.getByLabelText("Assumptions");
    fireEvent.change(notes, { target: { value: "Relief at 10 bar\n\n Fire case " } });
    fireEvent.blur(notes);
    expect(saved!.assumptions).toEqual(["Relief at 10 bar", "Fire case"]);
    const html = safetyHtml({ title: "<x>", lang: "en", statement: "s", facts: [], tables: [{ title: "T", head: ["a"], rows: [["<b>\nc"]] }, { title: "Empty", head: [], rows: [] }] });
    expect(html).toContain("&lt;b&gt;<br>c");
    expect(html).not.toContain("Empty");
  });
});
