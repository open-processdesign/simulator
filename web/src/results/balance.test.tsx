import { screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";
import i18n from "@/i18n";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { buildReport } from "@/report/model";
import { standardParts } from "@/report/parts";
import { reportHtml } from "@/report/render";
import type { Balance, RunResults } from "@/state/RunProvider";
import { renderWithApp } from "@/test/render";
import { conversion, kindOf } from "@/units/units";
import { balanceLimits } from "@/state/balanceLimits";
import { BalanceSection } from "./BalanceSection";

const q = (value: number, unit: string) => ({ value, unit });
const doc: Flowsheet = { ...emptyFlowsheet("t"), components: [{ id: "h2", name: "hydrogen", cas: "1333-74-0" }] };
// Display-only numbers; real ones come from the engine.
const balance: Balance = {
  overall: { mass_in: q(2, "kg/s"), mass_out: q(2, "kg/s"), mass_error: q(1e-12, "1"), heat: q(1500, "W"), work: q(0, "W"), enthalpy_in: q(0, "W"), enthalpy_out: q(1500, "W"), energy_error: q(-1e-9, "1") },
  components: { h2: { in: q(3, "mol/s"), out: q(1, "mol/s"), generated: q(-2, "mol/s"), error: q(0, "mol/s") } },
  units: { "R-1": { mass_in: q(2, "kg/s"), mass_out: q(1.98, "kg/s"), mass_error: q(-0.01, "1"), heat: q(0, "W"), work: q(0, "W") } },
};
const si = {
  unit: (n: string) => conversion(kindOf(n), "SI").unit,
  digits: (n: string) => conversion(kindOf(n), "SI").digits,
  toDisplay: (n: string, v: number) => conversion(kindOf(n), "SI").toDisplay(v),
};

describe("balance check (T146)", () => {
  beforeEach(async () => { await i18n.changeLanguage("en"); });

  it("shows the flowsheet, each unit and each component; round-off reads as zero", () => {
    renderWithApp(<BalanceSection balance={balance} doc={doc} />, doc);
    const table = screen.getByRole("table", { name: "Balance check" });
    expect(within(table).getByRole("row", { name: "Whole flowsheet 2.0000 2.0000 0.0000 1,500 0 0.0000" })).toBeInTheDocument();
    expect(within(table).getByRole("row", { name: "R-1 2.0000 1.9800 -1.0000 0 0 Missing term" })).toBeInTheDocument();
    expect(screen.getByRole("row", { name: "hydrogen 3.0000 -2.0000 1.0000" })).toBeInTheDocument();
  });

  it("is part of the report, and absent for results without it", () => {
    const results: RunResults = { engine: "x", engine_version: "x", converged: true, streams: {}, units: {}, balance };
    const html = (r: RunResults) => { const m = buildReport(doc, r, [], i18n.t, si, "en"); return reportHtml(m, standardParts(m, { svg: "<svg/>", width: 1, height: 1 }), "en"); };
    expect(html(results)).toContain("<h2>Balance check</h2>");
    expect(html({ ...results, balance: undefined })).not.toContain("Balance check");
  });
});

it("distinguishes missing terms from zero scales in both the view and the report", async () => {
  await i18n.changeLanguage("en");
  const empty = { ...balance,
    overall: { ...balance.overall, mass_in: q(0, "kg/s"), mass_out: q(0, "kg/s"),
      heat: q(0, "W"), enthalpy_out: q(0, "W") } };
  balanceLimits.set(empty, { mass: 0.0001, energy: 0.001 });
  renderWithApp(<BalanceSection balance={empty} doc={doc} />, doc);
  expect(screen.getAllByText("Zero denominator")).toHaveLength(2);
  expect(screen.getByText("Missing term")).toBeInTheDocument();
  expect(screen.getByText(/mass 0.0100% · energy 0.1000%/)).toBeInTheDocument();
  const results = { engine: "reference", engine_version: "x", converged: true, streams: {}, units: {}, balance: empty };
  const model = buildReport(doc, results, [], i18n.t, si, "en");
  expect(model.balance?.rows[0].filter(x => x === "Zero denominator")).toHaveLength(2);
  expect(model.balanceBasis).toContain("energy 0.1000%");
});
