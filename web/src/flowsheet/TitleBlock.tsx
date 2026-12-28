import { useTranslation } from "react-i18next";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useUnits } from "@/units/UnitSetProvider";

/** Drawing title block (T164): what the case is, and what the line colours mean after a run. */
export function TitleBlock({ solved, pid }: { solved: boolean; pid?: boolean }) {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const { set } = useUnits();
  return (
    <section aria-label={t("title_block.label")}
      className="pointer-events-none absolute right-3 top-3 z-[5] max-w-60 rounded-sm border border-border-strong bg-surface/90 text-xs">
      <p dir="auto" className="truncate border-b border-border px-2.5 py-1 font-medium">{doc.name}</p>
      <p className="num px-2.5 py-1 text-[11px] text-muted">{pid && `${t("pid.pid")} · `}{doc.thermo.package} · {t(`shell.unit_sets.${set}`)}</p>
      {pid && (
        <ul className="flex flex-wrap gap-x-3 border-t border-border px-2.5 py-1 text-[11px] text-muted">
          {(["process", "signal"] as const).map((line) => (
            <li key={line} className="flex items-center gap-1.5">
              <svg aria-hidden width={18} height={4}><path d="M0 2 H18" stroke="var(--opd-text)" strokeWidth={line === "process" ? 1.75 : 1} strokeDasharray={line === "signal" ? "5 3" : undefined} /></svg>
              {t(`pid.lines.${line}`)}
            </li>
          ))}
        </ul>
      )}
      {solved && !pid && (
        <ul className="flex flex-wrap gap-x-3 border-t border-border px-2.5 py-1 text-[11px] text-muted">
          {(["vapor", "liquid", "mixed"] as const).map((phase) => (
            <li key={phase} className="flex items-center gap-1.5">
              <span aria-hidden className="h-0.5 w-4" style={{ background: `var(--opd-phase-${phase})` }} />
              {t(`title_block.${phase}`)}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
