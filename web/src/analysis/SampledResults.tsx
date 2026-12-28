import { useTranslation } from "react-i18next";
import type { Quantity } from "@/opd/types";

type Row = { setting: Quantity; nominal: number | null; mean: number | null };
export type SampleGrid = { unit: string; nominal: Row | null; robust: Row | null; rows: Row[] };

export function SampledResults({ grid, paused }: { grid: SampleGrid; paused: boolean }) {
  const { t } = useTranslation();
  const number = (v: number | null) => v === null ? "—" : v.toPrecision(6);
  const setting = (r: Row) => `${number(r.setting.value)} ${r.setting.unit}`;
  return <section className="space-y-1 overflow-x-auto">
    {paused && <p>{t("sampledStudy.partial")}</p>}
    {(["nominal", "robust"] as const).map(k => <p key={k}>{t(`sampledStudy.${k}`)} · {grid[k] ? setting(grid[k]) : "—"}</p>)}
    {!!grid.rows.length && <>
      <table className="w-full text-right">
        <thead><tr><th>{t("analysis.study.input")}</th><th>{t("sampledStudy.base")}</th><th>{t("sampledStudy.mean")}</th></tr></thead>
        <tbody className="num">{grid.rows.map(r => <tr key={r.setting.value}>
          <td>{setting(r)}</td><td>{number(r.nominal)}</td><td>{number(r.mean)}</td>
        </tr>)}</tbody>
      </table>
      <p>{t("analysis.study.objective")} ({grid.unit}) · {t("sampledStudy.dash")}</p>
    </>}
  </section>;
}
