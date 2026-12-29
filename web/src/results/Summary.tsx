import { useTranslation } from "react-i18next";
import { Card, KeyFigures } from "@/analysis/shared";
import { formatNumber } from "@/lib/format";
import { openReport } from "@/reportIssue/openReport";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun, type RunResults } from "@/state/RunProvider";
import { showOnCanvas, useSelection } from "@/state/SelectionProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { residual } from "./balance";
import { ExplainedIssues, IssueList } from "./IssueList";

const sum = (values: number[]) => values.reduce((a, b) => a + b, 0);

/** State of the run, main numbers, feeds and products, and messages. */
export function Summary({ go }: { go: (section: string) => void }) {
  const { t } = useTranslation();
  const { run, stale, snapshot } = useRun();
  const current = snapshot.full?.results;
  if (run.state === "idle") return <p className="text-muted">{t("pages.results.empty")}</p>;
  if (run.state === "running") return <p className="text-muted">{t("run.running")}</p>;
  if (run.state === "cancelled") return <p className="text-muted">{t("run_identity.cancelled")}</p>;
  if (run.state === "failed") return <p role="alert" className="text-error">{t("results.engine_error", { error: run.error })} <button type="button" className="underline" onClick={() => openReport()}>{t("report_issue.short")}</button></p>;
  if (run.state !== "done") return null;
  const messages = run.issues.length > 0 && <Card title={t("results.messages")}>
    {run.preflight ? <IssueList issues={run.issues} inputs />
      : <ExplainedIssues issues={run.issues} results={current ?? null} />}
  </Card>;
  return (
    <>
      {(!stale || !run.converged) && <p role="status" className={run.converged ? "text-sm text-ok" : "text-sm text-error"}>
        {run.converged ? t("results.converged", { ms: run.ms, engine: run.results?.engine_version ?? "" })
          : t(run.preflight ? "status_bar.not_solved" : "results.not_converged")}
      </p>}
      {!run.converged && messages}
      {current?.balance && <Figures balance={current.balance} units={current.units} />}
      {current && <Terminals results={current} go={go} />}
      {run.converged && messages}
    </>
  );
}

function Figures({ balance, units }: { balance: NonNullable<RunResults["balance"]>; units: RunResults["units"] }) {
  const { t } = useTranslation();
  // A column takes heat in its condenser and gives it in its reboiler; the balance holds only the difference.
  const heat = Object.entries(balance.units).flatMap(([id, u]) => {
    const { condenser_duty, reboiler_duty } = units[id] ?? {};
    return condenser_duty || reboiler_duty ? [condenser_duty?.value ?? 0, reboiler_duty?.value ?? 0] : [u.heat?.value ?? 0];
  });
  const percent = (v: ReturnType<typeof residual>) => (typeof v !== "number" ? null : Math.abs(v) < 5e-7 ? 0 : v * 100);
  return (
    <KeyFigures items={[
      { label: t("results.summary.feed"), kind: "mass_flow", value: balance.overall.mass_in?.value ?? null },
      { label: t("results.summary.heating"), kind: "power", value: sum(heat.filter((q) => q > 0)) },
      { label: t("results.summary.cooling"), kind: "power", value: -sum(heat.filter((q) => q < 0)) || 0 },
      { label: t("results.summary.work"), kind: "power", value: balance.overall.work?.value ?? null },
      { label: `${t("balance.mass_error")} [%]`, kind: "number", value: percent(residual(balance.overall, "mass")), digits: 3 },
      { label: `${t("balance.energy_error")} [%]`, kind: "number", value: percent(residual(balance.overall, "energy")), digits: 3 }]} />
  );
}

/** Streams that enter and leave the flowsheet, with their main components. */
function Terminals({ results, go }: { results: RunResults; go: (section: string) => void }) {
  const { t, i18n } = useTranslation();
  const { doc } = useFlowsheet();
  const { setSelection } = useSelection();
  const units = useUnits();
  const type = Object.fromEntries(doc.units.map((u) => [u.id, u.type]));
  const names = Object.fromEntries(doc.components.map((c) => [c.id, c.name]));
  const rows = doc.streams.filter((s) => results.streams[s.id] && (type[s.from.unit] === "feed" || type[s.to.unit] === "product"))
    .map((s) => ({ ...s, feed: type[s.from.unit] === "feed", end: type[s.from.unit] === "feed" ? s.from.unit : s.to.unit }))
    .sort((a, b) => Number(b.feed) - Number(a.feed));
  if (!rows.length) return null;
  const kinds = ["temperature", "pressure", "mass_flow", "molar_flow"] as const;
  const show = (kind: string, v?: number) => (v === undefined ? "–" : formatNumber(units.toDisplay(kind, v), i18n.resolvedLanguage, units.digits(kind)));
  const label = (kind: string) => (kind === "mass_flow" ? t("properties.mass_flow") : t(`flowsheet.specs.${kind}`));
  const main = (fractions?: Record<string, number>) => Object.entries(fractions ?? {}).filter(([, x]) => x >= 0.005).sort((a, b) => b[1] - a[1]).slice(0, 3)
    .map(([id, x]) => `${names[id] ?? id} ${formatNumber(100 * x, i18n.resolvedLanguage, 1)}`).join(" · ");
  return (
    <Card title={t("results.summary.terminals")}>
      <div className="overflow-x-auto">
        <table aria-label={t("results.summary.terminals")} className="w-full text-sm">
          <thead className="border-b border-border text-xs text-muted"><tr>
            <th className="px-2 py-1.5 text-left font-medium">{t("flowsheet.stream")}</th>
            <th className="px-2 py-1.5 text-left font-medium">{t("flowsheet.unit")}</th>
            {kinds.map((k) => <th key={k} className="px-2 py-1.5 text-right font-medium">{label(k)} [{units.unit(k)}]</th>)}
            <th className="px-2 py-1.5 text-left font-medium">{t("results.summary.main")}</th>
          </tr></thead>
          <tbody>{rows.map((s) => {
            const state = results.streams[s.id];
            const name = doc.units.find((u) => u.id === s.end)?.label;
            return (
              <tr key={s.id} className="border-b border-border last:border-b-0">
                <td className="px-2 py-1"><button type="button" className="num hover:text-accent-strong" onClick={() => showOnCanvas(setSelection, { kind: "stream", id: s.id })}>{s.id}</button></td>
                <td className="px-2 py-1">{t(`units.${s.feed ? "feed" : "product"}`)} · {name || s.end}</td>
                {kinds.map((k) => <td key={k} className="num px-2 py-1 text-right">{show(k, state[k]?.value)}</td>)}
                <td className="px-2 py-1 text-muted">{main(state.mole_fractions)}</td>
              </tr>
            );
          })}</tbody>
        </table>
      </div>
      <button type="button" className="self-start text-sm text-accent-strong hover:underline" onClick={() => go("streams")}>{t("results.summary.all_streams")}</button>
    </Card>
  );
}
