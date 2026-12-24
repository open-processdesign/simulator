import { useState } from "react";
import { useTranslation } from "react-i18next";
import { NumberCell } from "@/components/NumberCell";
import { Button } from "@/components/ui/button";
import { formatNumber } from "@/lib/format";
import { useUnits } from "@/units/UnitSetProvider";
import { RowsEditor } from "./models/RowsEditor";
import { fromCurve, passingSize, validSizes, type Sizes } from "./particleSizes";

const COLUMNS = [{ key: "size", kind: "particle_size" }, { key: "passing", kind: "fraction" }];
const SELECT = "h-7 rounded-sm border border-border-strong bg-surface px-2 text-sm text-text";

/** The size distribution of a solid (T433): rows by hand or pasted, or from the curve of a named distribution. */
export function PsdEditor({ psd, onChange }: { psd: Sizes | undefined; onChange: (psd: Sizes | undefined) => void }) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const [draft, setDraft] = useState<Partial<Sizes[number]>[] | null>(null);
  const [curve, setCurve] = useState<"lognormal" | "rrsb">("lognormal");
  const [middle, setMiddle] = useState<number | null>(1e-4);
  const [spread, setSpread] = useState<number | null>(2);
  const rows = draft ?? psd ?? [];
  const change = (next: Partial<Sizes[number]>[]) => {
    if (!next.length) { setDraft(null); return onChange(undefined); }
    const good = validSizes(next);
    if (good) { setDraft(null); onChange(good); } else setDraft(next);
  };
  const ready = middle !== null && middle > 0 && spread !== null && (curve === "lognormal" ? spread > 1 : spread > 0);
  return (
    <details className="text-sm">
      <summary className="cursor-pointer text-muted">
        {t("flowsheet.psd.label")}{psd ? `: ${[0.1, 0.5, 0.9].map((s) => `d${100 * s} ${formatNumber(units.toDisplay("particle_size", passingSize(psd, s)), i18n.language, 1)}`).join(" · ")} ${units.unit("particle_size")}` : `: ${t("flowsheet.psd.none")}`}
      </summary>
      <div className="mt-2 flex flex-col gap-2">
        <RowsEditor title="" setting={{ table: "psd", columns: COLUMNS, example: [[1e-5, 0.1], [5e-5, 0.4], [1e-4, 0.7], [2e-4, 1]] }} rows={rows as Record<string, number>[]} onChange={change} />
        {draft && <p className="text-xs text-error">{t("flowsheet.psd.invalid")}</p>}
        <div className="flex flex-wrap items-end gap-2 text-xs text-muted">
          <label className="flex flex-col gap-1">{t("flowsheet.psd.curve")}
            <select className={SELECT} value={curve} onChange={(e) => setCurve(e.target.value as typeof curve)}>
              <option value="lognormal">{t("flowsheet.psd.lognormal")}</option><option value="rrsb">{t("flowsheet.psd.rrsb")}</option>
            </select>
          </label>
          <div className="w-20">{t(`flowsheet.psd.middle_${curve}`)} [{units.unit("particle_size")}]
            <NumberCell label={t(`flowsheet.psd.middle_${curve}`)} value={middle === null ? null : units.toDisplay("particle_size", middle)} onCommit={(v) => setMiddle(v === null ? null : units.fromDisplay("particle_size", v))} /></div>
          <div className="w-20">{t(`flowsheet.psd.spread_${curve}`)}<NumberCell label={t(`flowsheet.psd.spread_${curve}`)} value={spread} onCommit={setSpread} /></div>
          <Button type="button" variant="secondary" size="sm" disabled={!ready} onClick={() => change(fromCurve(curve, middle!, spread!))}>{t("flowsheet.psd.fill")}</Button>
        </div>
      </div>
    </details>
  );
}

