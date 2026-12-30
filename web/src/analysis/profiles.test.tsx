import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import flash from "../../../examples/flash-drum.opd.json";
import type { EngineClient } from "@/engine/client";
import { EngineProvider } from "@/engine/EngineProvider";
import type { Flowsheet } from "@/opd/types";
import { BOOK_KEY, Documents } from "@/state/Documents";
import { keepRevision } from "@/state/revisions";
import { fakeEngine } from "@/test/render";
import { ProfileComparison } from "./ProfileComparison";

const doc = flash as unknown as Flowsheet;
beforeEach(() => localStorage.clear());

it("solves the chosen versions and draws one unit on common axes (T228)", async () => {
  const id = "profile-test";
  localStorage.setItem(BOOK_KEY, JSON.stringify({ docs: [doc], ids: [id], index: 0 }));
  keepRevision({ ...doc, thermo: { ...doc.thermo, package: "SRK" } }, "user", "with SRK", id);
  keepRevision(doc, "user", "same inputs", id);
  const simulate = vi.fn(async (d: unknown) => {
    const srk = (d as Flowsheet).thermo.package === "SRK";
    const profile = { axis: { name: "volume", unit: "m3", values: srk ? [0, 2] : [0, 1] }, series: { temperature: { unit: "K", values: [300, srk ? 400 : 350] }, x_benzene: { unit: "1", values: [0.5, 0.2] } } };
    return { ms: 1, result: { converged: true, engine: "t", engine_version: "t", issues: [], document: { results: { profiles: srk ? { "R-1": profile, "R-2": profile } : { "R-1": profile } } } } };
  });
  render(<EngineProvider create={() => ({ ...fakeEngine(), simulate }) as unknown as EngineClient}><Documents><ProfileComparison /></Documents></EngineProvider>);
  expect(screen.queryByText(/same inputs/)).toBeNull();
  const box = screen.getByRole("checkbox", { name: /with SRK.*1 input differs/ });
  const solve = screen.getByRole("button", { name: "Solve and compare" });
  expect(solve).toBeDisabled();
  fireEvent.click(box);
  await waitFor(() => expect(solve).toBeEnabled());
  fireEvent.click(solve);
  expect(await screen.findByRole("img", { name: "R-1: Temperature" })).toBeInTheDocument();
  expect(simulate).toHaveBeenCalledTimes(2);
  fireEvent.change(screen.getByLabelText("Quantity"), { target: { value: "x_benzene" } });
  expect(screen.getByRole("img", { name: "R-1: x Benzene" })).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("Unit"), { target: { value: "R-2" } });
  expect(screen.getByText("Without this profile: Now.")).toBeInTheDocument();
});
