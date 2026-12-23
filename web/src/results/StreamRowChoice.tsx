import { useTranslation } from "react-i18next";
import type { Flowsheet } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";
import { setWorkspace, useWorkspace } from "@/state/workspace";
import { STATE_ROWS, rowKeys } from "./StreamTable";

/** Which rows the stream table shows (T140B). Files, CSV and reports always keep every value. */
export function StreamRowChoice({ results, doc }: { results: RunResults; doc: Flowsheet }) {
  const { t } = useTranslation();
  const { hiddenRows } = useWorkspace();
  const label = (key: string) => key === "mole_fractions" ? t("flowsheet.composition") : key === "mass_fraction" ? t("flowsheet.composition_mass")
    : t((STATE_ROWS as readonly string[]).includes(key) ? `flowsheet.specs.${key}` : `properties.${key}`);
  return (
    <details className="text-sm">
      <summary className="w-fit cursor-pointer text-muted hover:text-text">{t("results.rows")}</summary>
      <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 rounded-md border border-border bg-surface p-3">
        {rowKeys(results, doc).map((key) => (
          <label key={key} className="flex items-center gap-1.5">
            <input type="checkbox" checked={!hiddenRows.includes(key)} className="accent-[var(--opd-accent)]"
              onChange={(e) => setWorkspace({ hiddenRows: e.target.checked ? hiddenRows.filter((k) => k !== key) : [...hiddenRows, key] })} />
            {label(key)}
          </label>
        ))}
      </div>
    </details>
  );
}
