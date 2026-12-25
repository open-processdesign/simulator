import classroomAssignment from "../../../docs/assignments/flash-drum.opd.json";
import { beforeEach, describe, expect, it } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import i18n from "@/i18n";
import { App } from "@/App";
import type { EngineClient } from "@/engine/client";
import type { EngineResult } from "@/engine/bootstrap";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";
import { decodeShare, readShareHash } from "@/state/share";
import { fakeEngine, renderWithApp } from "@/test/render";
import { ResultsPage } from "@/results/ResultsPage";
import { RunButton } from "@/results/RunButton";
import {
  allowedInAssignment, buildAssignment, checkTarget, listInputs, listTargets, makeTarget,
} from "./assignment";

const q = (value: number, unit: string) => ({ value, unit });
const base: Flowsheet = {
  ...emptyFlowsheet("Flash drum"),
  components: [{ id: "benzene", name: "benzene", cas: "71-43-2" }, { id: "toluene", name: "toluene", cas: "108-88-3" }],
  units: [{ id: "FEED", type: "feed" }, { id: "F-1", type: "flash", specs: { temperature: q(368.15, "K"), pressure: q(101325, "Pa") } },
    { id: "P", type: "product" }],
  streams: [
    { id: "S1", from: { unit: "FEED", port: "out" }, to: { unit: "F-1", port: "in" },
      state: { temperature: q(350, "K"), pressure: q(101325, "Pa"), molar_flow: q(100, "mol/s"), mole_fractions: { benzene: 0.5, toluene: 0.5 } } },
    { id: "S2", from: { unit: "F-1", port: "vapor" }, to: { unit: "P", port: "in" } },
  ],
};
// Numbers below only exercise the check; real numbers always come from the engine.
const results: RunResults = {
  engine: "reference", engine_version: "test", converged: true,
  streams: { S2: { temperature: q(368.15, "K"), molar_flow: q(43.76, "mol/s"), mole_fractions: { benzene: 0.6211, toluene: 0.3789 } } },
  units: { "F-1": { duty: q(1653369, "W"), vapor_fraction: q(0.4376, "1") } },
};

describe("assignment checks", () => {
  it("accepts results within the tolerance and never stores the value", async () => {
    const target = await makeTarget({ kind: "unit", id: "F-1", name: "duty" }, 1653369, "W", 0.02);
    const { salt, hash, ...readable } = target; // the random salt and the hash can hold any digits by chance
    expect(JSON.stringify(readable)).not.toMatch(/1653/);
    expect(salt).toMatch(/^[0-9a-f]{16}$/);
    expect(hash).toMatch(/^[0-9a-f]{16}$/);
    expect(await checkTarget(target, 1653369)).toBe(true);
    expect(await checkTarget(target, 1653369 * 1.015)).toBe(true);
    expect(await checkTarget(target, 1653369 * 0.985)).toBe(true);
    expect(await checkTarget(target, 1653369 * 1.03)).toBe(false);
    expect(await checkTarget(target, -1653369)).toBe(false);
  });

  it("uses an absolute tolerance near zero", async () => {
    const target = await makeTarget({ kind: "stream", id: "S2", name: "mole_fraction", component: "toluene" }, 0, "1", 0.02);
    expect(await checkTarget(target, 1e-5)).toBe(true); // within 0.02 × 1e-3
    expect(await checkTarget(target, 1e-4)).toBe(false);
  });

  it("builds the student file: chosen inputs removed, no results, targets hashed", async () => {
    const inputs = listInputs(base);
    expect(inputs.map((i) => `${i.id}.${i.name}`)).toEqual(["F-1.temperature", "F-1.pressure", "S1.temperature", "S1.pressure", "S1.molar_flow", "S1.mole_fractions"]);
    const refs = listTargets(results, base);
    expect(refs.some((r) => r.name === "mole_fraction" && r.component === "benzene")).toBe(true);
    const student = await buildAssignment({ ...base, results: { converged: true } }, results, {
      title: "Find the flash temperature", instructions: " Hit 43.8 mol/s of vapour. ",
      inputs: [inputs[0]], targets: [{ kind: "stream", id: "S2", name: "molar_flow" }], tolerance: 0.01,
    });
    expect(student.results).toBeUndefined();
    expect(student.units[1].specs).toEqual({ pressure: q(101325, "Pa") });
    expect(student.assignment?.instructions).toBe("Hit 43.8 mol/s of vapour.");
    expect(student.assignment?.targets).toHaveLength(1);
    expect(await checkTarget(student.assignment!.targets[0], 43.76)).toBe(true);
  });

  it("locks everything but the open inputs", async () => {
    const doc = { ...base, assignment: { title: "t", inputs: [{ kind: "unit" as const, id: "F-1", name: "temperature" }], targets: [] } };
    expect(allowedInAssignment(doc, { type: "set_spec", id: "F-1", name: "temperature", quantity: q(370, "K") })).toBe(true);
    expect(allowedInAssignment(doc, { type: "set_spec", id: "F-1", name: "pressure", quantity: q(2e5, "Pa") })).toBe(false);
    expect(allowedInAssignment(doc, { type: "set_stream_state", id: "S1", field: "pressure", quantity: null })).toBe(false);
    expect(allowedInAssignment(doc, { type: "remove_unit", id: "F-1" })).toBe(false);
    expect(allowedInAssignment(doc, { type: "set_package", package: "SRK" })).toBe(false);
    expect(allowedInAssignment(doc, { type: "move_unit", id: "F-1", x: 1, y: 2 })).toBe(true);
    expect(allowedInAssignment(base, { type: "remove_unit", id: "F-1" })).toBe(true);
  });
});

const solved: EngineResult = { converged: true, engine: "reference", engine_version: "test", document: { results }, issues: [] };
const engine = (): EngineClient => ({ ...fakeEngine(), simulate: async () => ({ result: solved, ms: 3 }) });

describe("instructor and student views", () => {
  beforeEach(async () => {
    await i18n.changeLanguage("en");
    window.location.hash = "#/results";
  });

  it("instructor makes an assignment link from a solved process", async () => {
    const user = userEvent.setup();
    renderWithApp(<><RunButton /><ResultsPage /></>, base, engine);
    await waitFor(() => expect(screen.getByRole("button", { name: "Run" })).toBeEnabled());
    await user.click(screen.getByRole("button", { name: "Run" }));
    await user.click(await screen.findByRole("button", { name: "Assignment" }));
    expect(screen.getByRole("button", { name: "Copy assignment link" })).toBeDisabled();
    await user.click(screen.getByRole("checkbox", { name: "F-1 · Temperature" }));
    await user.click(screen.getByRole("checkbox", { name: "F-1 · Duty" }));
    await user.click(screen.getByRole("button", { name: "Copy assignment link" }));
    const url = (await screen.findByRole("textbox", { name: "Assignment link" }) as HTMLInputElement).value;
    const share = readShareHash(url.slice(url.indexOf("#")))!;
    expect(share.mode).toBe("copy");
    const student = (await decodeShare(share.payload))!;
    expect(student.assignment?.inputs).toEqual([{ kind: "unit", id: "F-1", name: "temperature" }]);
    expect(student.units[1].specs?.temperature).toBeUndefined();
  });

  it("student sees the assignment, locked inputs and pass/fail without the answers", async () => {
    const user = userEvent.setup();
    const student = await buildAssignment(base, results, {
      title: "Flash homework", instructions: "",
      inputs: [{ kind: "unit", id: "F-1", name: "temperature" }],
      targets: [{ kind: "unit", id: "F-1", name: "duty" }, { kind: "stream", id: "S2", name: "molar_flow" }],
      tolerance: 0.02,
    });
    // The student's run gives a different vapour flow than the instructor's.
    const theirs: EngineResult = { ...solved, document: { results: { ...results,
      streams: { S2: { ...results.streams.S2, molar_flow: q(40, "mol/s") } } } } };
    const theirEngine = (): EngineClient => ({ ...fakeEngine(), simulate: async () => ({ result: theirs, ms: 3 }) });
    renderWithApp(<App />, student, theirEngine);
    expect(screen.getByText("Assignment: Flash homework", { selector: "span" })).toBeInTheDocument();
    expect(await screen.findByText("Run the simulation, then your results are checked here.")).toBeInTheDocument();
    expect(screen.queryByText("Make an assignment (for instructors)")).not.toBeInTheDocument();
    await waitFor(() => expect(screen.getAllByRole("button", { name: "Run" })[0]).toBeEnabled());
    await user.click(screen.getAllByRole("button", { name: "Run" })[0]);
    expect(await screen.findByText("1 of 2 results within tolerance.")).toBeInTheDocument();
    expect(screen.getByText("within tolerance")).toBeInTheDocument();
    expect(screen.getByText("not within tolerance")).toBeInTheDocument();
    expect(screen.queryByText(/43[.,]76/)).not.toBeInTheDocument();
  });

  it("opens the shipped assignment and checks its targets through Results", async () => {
    const user = userEvent.setup();
    // Known outputs from the reference solve, independently checked by the engine suite.
    const fixtureResults: RunResults = {
      ...results, units: {}, streams: {
        S2: { molar_flow: q(43.76355541428799, "mol/s"), mole_fractions: { benzene: 0.6211145151214208 } },
      },
    };
    const fixtureEngine = (): EngineClient => ({
      ...fakeEngine(),
      simulate: async () => ({ result: { ...solved, document: { results: fixtureResults } }, ms: 3 }),
    });
    renderWithApp(<App />, emptyFlowsheet("Untitled"), fixtureEngine);
    await user.upload(
      screen.getByLabelText("Open…", { selector: "input" }),
      new File([JSON.stringify(classroomAssignment)], "flash-drum.opd.json", { type: "application/json" }),
    );
    expect(await screen.findByText("Assignment: Benzene-toluene flash drum", { selector: "span" })).toBeInTheDocument();
    await waitFor(() => expect(window.location.hash).toBe("#/flowsheet"));
    await user.click(screen.getByRole("link", { name: "Check answers" }));
    await waitFor(() => expect(screen.getAllByRole("button", { name: "Run" })[0]).toBeEnabled());
    await user.click(screen.getAllByRole("button", { name: "Run" })[0]);
    expect(await screen.findByText("2 of 2 results within tolerance.")).toBeInTheDocument();
  });
});
