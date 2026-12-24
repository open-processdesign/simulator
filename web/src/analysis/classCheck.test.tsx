import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import classroom from "../../../docs/assignments/flash-drum.opd.json";
import { makeTarget } from "@/assignment/assignment";
import { assignmentOf, assignmentSet, changedInputs, emptyInputs, parseDocuments, withAnswers, type AssignmentDoc } from "@/assignment/classroom";
import type { EngineClient } from "@/engine/client";
import type { Flowsheet } from "@/opd/types";
import { fakeEngine, renderWithApp } from "@/test/render";
import { ClassCheck } from "./ClassCheck";

const given = classroom as unknown as AssignmentDoc;
const open = given.assignment.inputs[0];
const answer = (value: number, over: Partial<Flowsheet> = {}): Flowsheet => ({ ...given, units: given.units.map((u) => (u.id === open.id ? { ...u, specs: { ...u.specs, [open.name]: { value, unit: "K" } } } : u)), ...over });

it("takes only the open inputs from a student file (T320)", () => {
  expect(open).toMatchObject({ kind: "unit", name: "temperature" });
  expect(emptyInputs(given, given)).toHaveLength(given.assignment.inputs.length);
  expect(changedInputs(given, answer(368))).toEqual([]);
  const cheat = answer(368, { thermo: { ...given.thermo, package: "ideal" as never } });
  expect(changedInputs(given, cheat)).toHaveLength(1);
  const solved = withAnswers(given, cheat);
  expect(solved.thermo).toEqual(given.thermo);
  expect(solved.units.find((u) => u.id === open.id)!.specs![open.name]).toEqual({ value: 368, unit: "K" });
});

it("reads a set of assignments and refuses a damaged one", async () => {
  const second = { ...given, assignment: { ...given.assignment, title: "Second", targets: [await makeTarget({ kind: "unit", id: open.id, name: "duty" }, 5, "W", 0.02)] } };
  const parsed = parseDocuments(assignmentSet("Week 1", [given, second]));
  expect(parsed.ok && parsed.docs.map((d) => d.assignment!.title)).toEqual([given.assignment.title, "Second"]);
  expect(assignmentOf(second, [given, second])).toBe(second);
  expect(assignmentOf({ ...given, assignment: undefined }, [given])).toBeUndefined();
  expect(parseDocuments('{"format":"opd-assignment-set","version":"0.1","assignments":[{}]}')).toEqual({ ok: false, reason: "format" });
  expect(parseDocuments("null")).toEqual({ ok: false, reason: "format" });
  expect(parseDocuments("{")).toEqual({ ok: false, reason: "json" });
});

it("checks the files of a class", async () => {
  const mine: AssignmentDoc = { ...given, assignment: { ...given.assignment, targets: [await makeTarget({ kind: "unit", id: open.id, name: "duty" }, 1000, "W", 0.02)] } };
  // The duty of this fake engine follows the student's temperature.
  const simulate = vi.fn(async (d: unknown) => {
    const T = (d as Flowsheet).units.find((u) => u.id === open.id)!.specs!.temperature!.value;
    return { ms: 1, result: { converged: true, engine: "t", engine_version: "t", issues: [], document: { results: { streams: {}, units: { [open.id]: { duty: { value: T === 368 ? 1005 : 2000, unit: "W" } } } } } } };
  });
  renderWithApp(<ClassCheck />, undefined, () => ({ ...fakeEngine(), simulate }) as unknown as EngineClient);
  const file = (name: string, doc: unknown) => { const f = new File([], name); f.text = async () => JSON.stringify(doc); return f; };
  const choose = (label: string, files: File[]) => fireEvent.change(screen.getByLabelText(label, { selector: "input" }), { target: { files } });
  choose("Open assignments", [file("mine.opd.json", mine), file("plain.opd.json", { ...given, assignment: undefined })]);
  expect(await screen.findByText("plain.opd.json is not an assignment.")).toBeInTheDocument();
  const done = (T: number, over = {}) => ({ ...answer(T, over), assignment: mine.assignment });
  choose("Open student files", [file("ada.opd.json", done(368)), file("ben.opd.json", done(400, { thermo: { ...given.thermo, package: "ideal" } })), file("cem.opd.json", mine), file("other.opd.json", given)]);
  expect(await screen.findByText("other.opd.json belongs to none of these assignments.")).toBeInTheDocument();
  const check = screen.getByRole("button", { name: "Check all" });
  await waitFor(() => expect(check).toBeEnabled());
  fireEvent.click(check);
  const row = async (name: string) => within(await screen.findByRole("row", { name: new RegExp(`^${name}`) }));
  expect((await row("ada")).getByText("1/1")).toBeInTheDocument();
  expect((await row("ben")).getByText("0/1")).toBeInTheDocument();
  expect((await row("ben")).getByText("1 locked input was changed.")).toBeInTheDocument();
  expect((await row("cem")).getByText(/open input.* empty/)).toBeInTheDocument();
  expect(simulate).toHaveBeenCalledTimes(2);
});
