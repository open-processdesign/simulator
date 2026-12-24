import { Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { Button } from "@/components/ui/button";
import type { SolidFlow, Stream } from "@/opd/types";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { PsdEditor } from "./PsdEditor";

/** Names the file format accepts for a solid. */
const NAME = /^[A-Za-z][A-Za-z0-9_-]{0,63}$/;

/** Inert solids a feed carries beside its fluid (T159B2) with their size distribution (T433). */
export function SolidsEditor({ stream, disabled }: { stream: Stream; disabled: boolean }) {
  const { t } = useTranslation();
  const { dispatch } = useFlowsheet();
  const solids = stream.state?.solids ?? {};
  const names = Object.keys(solids);
  const [name, setName] = useState("");
  const wanted = name.trim();
  const problem = !wanted ? "" : !NAME.test(wanted) ? t("flowsheet.solids.bad_name") : names.includes(wanted) ? t("flowsheet.solids.taken") : "";
  const save = (next: Record<string, SolidFlow>) => dispatch({ type: "set_solids", id: stream.id, solids: next });
  const set = (id: string, field: "density" | "specific_heat", value: number | null) => {
    if (value !== null && value <= 0) return;
    const { [field]: _old, ...rest } = solids[id];
    save({ ...solids, [id]: value === null ? rest : { ...rest, [field]: value } });
  };
  const add = () => {
    if (!wanted || problem) return;
    save({ ...solids, [wanted]: { mass_flow: 0 } });
    setName("");
  };
  if (disabled && !names.length) return null;
  return (
    <details open={names.length > 0} className="mt-2">
      <summary className="cursor-pointer text-sm font-semibold">{t("flowsheet.solids.label")}</summary>
      <div className="mt-2 flex flex-col gap-3">
        <p className="text-xs text-subtle">{t("flowsheet.solids.help")}</p>
        {names.map((id) => (
          <fieldset key={id} disabled={disabled} className="flex min-w-0 flex-col gap-2 border-0 border-t border-border p-0 pt-2">
            <div className="flex items-center justify-between">
              <span className="num text-sm">{id}</span>
              <Button type="button" variant="ghost" size="sm" aria-label={t("flowsheet.solids.remove", { name: id })}
                onClick={() => save(Object.fromEntries(Object.entries(solids).filter(([key]) => key !== id)))}><Trash2 aria-hidden /></Button>
            </div>
            <QuantityField label={t("properties.mass_flow")} name="mass_flow" value={solids[id].mass_flow}
              onCommit={(v) => (v ?? 0) >= 0 && save({ ...solids, [id]: { ...solids[id], mass_flow: v ?? 0 } })} />
            <QuantityField label={t("flowsheet.solids.density")} name="density" value={solids[id].density} onCommit={(v) => set(id, "density", v)} />
            <QuantityField label={t("flowsheet.solids.specific_heat")} name="specific_heat" value={solids[id].specific_heat} onCommit={(v) => set(id, "specific_heat", v)} />
            <PsdEditor psd={solids[id].psd} onChange={(psd) => { const { psd: _old, ...rest } = solids[id]; save({ ...solids, [id]: psd ? { ...rest, psd } : rest }); }} />
          </fieldset>
        ))}
        {!disabled && (
          <form className="flex items-end gap-2" onSubmit={(e) => { e.preventDefault(); add(); }}>
            <label className="flex min-w-0 flex-1 flex-col gap-1 text-xs text-muted">{t("flowsheet.solids.name")}
              <input value={name} onChange={(e) => setName(e.target.value)} aria-invalid={!!problem}
                className="h-7 min-w-0 rounded-sm border border-border-strong bg-surface px-2 text-sm text-text" />
            </label>
            <Button type="submit" variant="secondary" size="sm" disabled={!wanted || !!problem}><Plus aria-hidden />{t("flowsheet.solids.add")}</Button>
          </form>
        )}
        {problem && <p className="text-xs text-error">{problem}</p>}
      </div>
    </details>
  );
}
