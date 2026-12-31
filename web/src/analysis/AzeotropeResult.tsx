import { useTranslation } from "react-i18next";
import type { AnalysisResult, EngineIssue } from "@/engine/bootstrap";
import type { Flowsheet, Quantity } from "@/opd/types";
import { Button } from "@/components/ui/button";
import { useUnits } from "@/units/UnitSetProvider";
import { TernaryChart, XYChart, type XYPoint } from "./charts";
import { FieldHeading } from "./fields";
import { rowsOf } from "./shared";
import type { SplitRequest } from "./azeotropeRequest";

interface Evidence {
  curves?: AnalysisResult["curves"];
  residue_branches?: { x: number[]; dx_dtau: number[] }[];
  boiling_temperature?: Quantity;
  boiling_tie_line?: Quantity[];
  cooled_azeotrope?: { heavy_key_fraction: Quantity; light_key_fraction: Quantity };
}
export interface SplitResult {
  ok: boolean;
  status: "candidate" | "refused" | "invalid_input" | "not_converged" | "specifications_not_met" | "solved";
  reason: string;
  issues: EngineIssue[];
  evidence: Evidence;
  document?: Flowsheet;
  products?: Record<string, { stream: string; molar_flow: Quantity; purity: Quantity; recovery: Quantity }>;
  solved_recycle?: Quantity;
  failures?: string[];
}

type NumberText = (v: number, digits: number) => string;

export function AzeotropeResultView({ screen, solved, request, names, number, open }: {
  screen: SplitResult; solved?: SplitResult; request: SplitRequest; names: Record<string, string>; number: NumberText;
  open?: ((doc: Flowsheet) => void) | null;
}) {
  const { t } = useTranslation();
  const units = useUnits();
  const text = (key: string) => t(`azeotrope_form.${key}`);
  const value = (kind: string, quantity: Quantity) => `${number(units.toDisplay(kind, quantity.value), units.digits(kind))} ${units.unit(kind)}`;
  const reason = (code: string) => t(`azeotrope_form.reasons.${code}`, { defaultValue: code });
  const { evidence } = screen;
  const ids = [request.key, ...Object.keys(request.feed.mole_fractions).filter((id) => id !== request.key), ...(request.solvent ? [request.solvent] : [])];
  const title = request.mode === "extractive" ? t("analysis.residue.title") : text("tie_line");
  const results = solved?.document?.results?.units as Record<string, Record<string, Quantity>> | undefined;
  const duties = (solved?.document?.units ?? []).flatMap(({ id, type }) => {
    const unit = results?.[id];
    const keys = type === "heater" ? ["duty"] : ["condenser_duty", "reboiler_duty"];
    return keys.flatMap((key) => unit?.[key]?.unit === "W" ? [{ id, key, quantity: unit[key] }] : []);
  });
  const tie = (ends: Quantity[]) => ends.map((q) => number(q.value, 6)).join(" – ");
  return (
    <>
      <section aria-label={title} className="min-w-0 rounded-md border border-border bg-surface p-4">
        <FieldHeading>{title}</FieldHeading>
        <p className="mt-2 text-sm font-medium">{text(screen.ok ? "possible" : "refused")}</p>
        <p className="break-words text-sm text-muted">{reason(screen.reason)}</p>
        {evidence.curves?.length ? <TernaryChart title={title} names={ids.map((id) => names[id])} region={[]} marks={[]}
          paths={evidence.curves.map((c) => ({ kind: c.kind, points: rowsOf(c.columns, ids.map((id) => `x_${id}`)) }))} /> : null}
        {evidence.boiling_tie_line && <p className="mt-2 text-sm">{text("boiling_tie_line")} <span className="num">{tie(evidence.boiling_tie_line)}
          {evidence.boiling_temperature && ` · ${value("temperature", evidence.boiling_temperature)}`}</span></p>}
        {evidence.cooled_azeotrope && <p className="text-sm">{text("cooled_tie_line")} <span className="num">{tie([
          evidence.cooled_azeotrope.heavy_key_fraction, evidence.cooled_azeotrope.light_key_fraction,
        ])}</span></p>}
        {evidence.residue_branches?.length ? <XYChart title={t("analysis.residue.title")} xLabel={`${text("mole_fraction")} · ${names[request.key]}`}
          yLabel="dx/dτ" legend={false} lines={evidence.residue_branches.map((branch, index) => ({
            id: String(index), name: names[ids[1 - index]], color: `var(--opd-series-${index + 1})`,
            points: branch.x.map((x, i): XYPoint => [x, branch.dx_dtau[i]]),
          }))} /> : null}
      </section>
      {solved && <section aria-label={text("solution")} className="min-w-0 rounded-md border border-border bg-surface p-4">
        <FieldHeading>{text("solution")}</FieldHeading>
        <p className="mt-2 text-sm">{reason(solved.reason)}</p>
        {!!solved.failures?.length && <ul className="list-disc pl-5 text-sm text-warn-text">{solved.failures.map((code) => <li key={code}>
          {t(`azeotrope_form.reasons.${code}`, { defaultValue: t(`issues.${code}`, { defaultValue: code }) })}
        </li>)}</ul>}
        {Object.entries(solved.products ?? {}).map(([id, product]) => (
          <div key={id} className="mt-3 border-t border-border pt-2 text-sm">
            <h4 className="break-words font-medium">{names[id]} · {product.stream}</h4>
            <dl className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-2">
              <dt>{t("flowsheet.specs.molar_flow")}</dt><dd className="num text-right">{value("molar_flow", product.molar_flow)}</dd>
              {(["purity", "recovery"] as const).map((key) => <div key={key} className="contents">
                <dt>{t(`analysis.sequences.${key}`)} / {t("analysis.sequences.target")}</dt>
                <dd className={`num text-right ${product[key].value + 5e-6 < request[key] ? "text-warn-text" : ""}`}>
                  {number(product[key].value, 6)} / ≥ {number(request[key], 6)}
                </dd>
              </div>)}
            </dl>
          </div>
        ))}
        {solved.solved_recycle && <p className="mt-3 text-sm">{text("recycle")} <span className="num">{value("molar_flow", solved.solved_recycle)}</span></p>}
        {duties.length > 0 && <div className="mt-3">
          <FieldHeading>{text("duties")}</FieldHeading>
          <dl className="mt-2 grid grid-cols-[minmax(0,1fr)_auto] gap-x-2 text-sm">
            {duties.map(({ id, key, quantity }) => <div key={`${id}.${key}`} className="contents">
              <dt>{id} · {t(`analysis.plant_data.quantities.${key}`)}</dt>
              <dd className="num text-right">{value("power", quantity)}</dd>
            </div>)}
          </dl>
        </div>}
        {open && solved.document?.results && <Button type="button" size="sm" className="mt-3" onClick={() => {
          open({ ...solved.document!, name: `${text("document")} · ${names[request.key]} / ${names[ids[1]]}` });
        }}>{t("analysis.sequences.open")}</Button>}
      </section>}
    </>
  );
}
