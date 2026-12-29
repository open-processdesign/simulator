import { beforeAll, beforeEach, describe, expect, it } from "vitest";
import { act, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import i18n from "@/i18n";
import type { EngineClient } from "@/engine/client";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { RunButton } from "@/results/RunButton";
import { fakeEngine, renderWithApp } from "@/test/render";
import { issueLink, LONGEST_LINK, reportText } from "./issue";
import { openReport } from "./openReport";
import { loadIssueDialog, ReportWindow } from "./ReportWindow";

const doc: Flowsheet = { ...emptyFlowsheet("Secret process"), components: [{ id: "benzene", name: "Benzene" }], units: [{ id: "H-1", type: "heater" }] };
const q = (value: number, unit: string) => ({ value, unit });
const engine = (): EngineClient => ({ ...fakeEngine(), simulate: async () => ({ ms: 1, result: { converged: true, engine: "reference", engine_version: "opd-reference 9.9", issues: [],
  document: { results: { engine: "reference", engine_version: "opd-reference 9.9", converged: true, streams: {}, units: { "H-1": { duty: q(1234.5, "W") } } } } } }) });

describe("reporting a wrong result (T1020)", () => {
  beforeAll(async () => { await loadIssueDialog(); });
  beforeEach(async () => { await i18n.changeLanguage("en"); });

  it("names the value and the versions, and leaves the flowsheet out until it is ticked", async () => {
    const user = userEvent.setup();
    renderWithApp(<><RunButton /><ReportWindow /></>, doc, engine);
    await waitFor(() => expect(screen.getByRole("button", { name: "Run" })).toBeEnabled());
    await user.click(screen.getByRole("button", { name: "Run" }));
    act(() => openReport("H-1"));
    const preview = screen.getByLabelText("The whole report");
    expect(screen.getByRole("button", { name: "Continue on GitHub" })).toBeDisabled();
    await user.selectOptions(screen.getByLabelText("Value"), "duty");
    await user.type(screen.getByLabelText("What is wrong?"), "Too small");
    expect(preview).toHaveTextContent("`H-1` (heater), duty: **1234.5 W**");
    expect(preview).toHaveTextContent("engine opd-reference 9.9");
    expect(preview).not.toHaveTextContent("Secret process");
    const link = new URL(screen.getByRole("link", { name: "Continue on GitHub" }).getAttribute("href")!);
    expect(link.origin + link.pathname).toBe("https://github.com/open-processdesign/simulator/issues/new");
    // What the link carries is what the window shows.
    expect(`${link.searchParams.get("title")}\n\n${link.searchParams.get("body")}`).toBe(preview.textContent);
    await user.click(screen.getByRole("checkbox"));
    expect(preview).toHaveTextContent("Secret process");
  });

  it("keeps the text inside its block and the link inside GitHub's limit", () => {
    expect(reportText({ kind: "error", text: "x", error: "a```b" })).toContain("a'''b");
    expect(issueLink("t", "y".repeat(LONGEST_LINK))).toBeNull();
    expect(reportText({ kind: "wrong_result", text: "x", flowsheet: { ...doc, economics: { a: 1 } } as never })).not.toContain("economics");
  });
});
