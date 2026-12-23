import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { QuantityField } from "@/components/QuantityField";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { DEFAULT_SCHEME, mappingProblem, prefixOf, renumber, type TagScheme } from "@/state/tags";
import { Card, Choice } from "./shared";

/** Tag scheme and collision-free renumbering of all units (T273). */
export function TagTool() {
  const { t } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  const [scheme, setScheme] = useState<TagScheme>({ ...DEFAULT_SCHEME, keep: ["feed", "product"] });
  const [applied, setApplied] = useState(false);
  const types = [...new Set(doc.units.map((u) => u.type))];
  const mapping = useMemo(() => renumber(doc, scheme), [doc, scheme]);
  const problem = mappingProblem(doc, mapping);
  const changes = doc.units.filter((u) => mapping[u.id] && mapping[u.id] !== u.id);
  const set = (part: Partial<TagScheme>) => { setScheme({ ...scheme, ...part }); setApplied(false); };
  const field = "h-7 w-[11.5rem] rounded-sm border border-border-strong bg-surface px-2 text-sm text-text";
  return (
    <div className="flex flex-col items-start gap-5 xl:flex-row">
      <form aria-label={t("tags.scheme")} className="flex w-full shrink-0 flex-col gap-2.5 rounded-md border border-border bg-surface p-4 sm:w-[23rem]"
        onSubmit={(e) => { e.preventDefault(); if (!problem && changes.length) { dispatch({ type: "retag", mapping }); setApplied(true); } }}>
        <label className="flex items-center justify-between gap-2 text-sm text-muted">
          {t("tags.separator")}
          <input value={scheme.separator} maxLength={1} onChange={(e) => set({ separator: e.target.value.replace(/[^_-]/g, "") })} className={field} />
        </label>
        <QuantityField label={t("tags.start")} name="number" value={scheme.start} onCommit={(v) => v !== null && v >= 0 && set({ start: Math.round(v) })} />
        <QuantityField label={t("tags.digits")} name="number" value={scheme.digits} onCommit={(v) => v !== null && v >= 0 && v <= 6 && set({ digits: Math.round(v) })} />
        <Choice label={t("tags.order")} value={scheme.order} onChange={(v) => set({ order: v as TagScheme["order"] })}
          options={(["drawing", "file"] as const).map((value) => ({ value, label: t(`tags.orders.${value}`) }))} />
        <h2 className="mt-1 text-sm font-semibold">{t("tags.prefixes")}</h2>
        {types.map((type) => (
          <div key={type} className="flex items-center justify-between gap-2 text-sm text-muted">
            <label htmlFor={`prefix-${type}`}>{t(`units.${type}`, { defaultValue: type })}</label>
            <span className="flex items-center gap-2">
              <input id={`prefix-${type}`} value={prefixOf(type, scheme)} className={`${field} w-20`}
                onChange={(e) => set({ prefixes: { ...scheme.prefixes, [type]: e.target.value.replace(/[^A-Za-z0-9_-]/g, "") } })} />
              <label className="flex items-center gap-1 text-xs">
                <input type="checkbox" checked={scheme.keep.includes(type)}
                  onChange={(e) => set({ keep: e.target.checked ? [...scheme.keep, type] : scheme.keep.filter((k) => k !== type) })} />
                {t("tags.keep")}
              </label>
            </span>
          </div>
        ))}
        {doc.assignment && <p className="text-sm text-muted">{t("tags.problems.locked")}</p>}
        {problem && problem !== "locked" && <p role="alert" className="text-sm text-error">{t(`tags.problems.${problem}`)}</p>}
        <Button type="submit" className="mt-1 self-end" disabled={readOnly || !!problem || !changes.length}>{t("tags.apply")}</Button>
      </form>
      <section aria-live="polite" className="flex w-full min-w-0 flex-1 flex-col gap-4">
        {applied && <p className="text-sm text-muted">{t("tags.applied")}</p>}
        <Card title={t("tags.preview")}>
          {!changes.length ? <p className="text-sm text-muted">{t("tags.nothing")}</p> : (
            <table className="w-full text-sm">
              <thead className="border-b border-border text-xs text-muted">
                <tr><th className="px-2 py-1.5 text-left font-medium">{t("tags.old")}</th><th className="px-2 py-1.5 text-left font-medium">{t("tags.new")}</th>
                  <th className="px-2 py-1.5 text-left font-medium">{t("tags.type")}</th></tr>
              </thead>
              <tbody>{changes.map((u) => (
                <tr key={u.id} className="border-b border-border last:border-b-0">
                  <td className="px-2 py-1">{u.id}</td><td className="px-2 py-1">{mapping[u.id]}</td><td className="px-2 py-1">{t(`units.${u.type}`, { defaultValue: u.type })}</td>
                </tr>
              ))}</tbody>
            </table>
          )}
        </Card>
      </section>
    </div>
  );
}
