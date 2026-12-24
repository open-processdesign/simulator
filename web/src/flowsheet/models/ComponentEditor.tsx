import { useTranslation } from "react-i18next";
import { NumberCell } from "@/components/NumberCell";
import { useUnits } from "@/units/UnitSetProvider";
import type { Setting } from "./types";

type ComponentSetting = Extract<Setting, { perComponent: string }>;

/** Numbers of a unit that belong to the components, such as permeances: one row for each component of the flowsheet. */
export function ComponentEditor({ setting, components, options, onChange }: {
  setting: ComponentSetting; components: { id: string; name: string }[]; options: Record<string, unknown>; onChange: (options: Record<string, unknown>) => void;
}) {
  const { t } = useTranslation();
  const units = useUnits();
  const given = (key: string) => (options[key] ?? {}) as Record<string, number>;
  const heading = (c: ComponentSetting["columns"][number]) => {
    const unit = units.unit(c.kind);
    return `${t(`unit_models.columns.${c.key}`)}${unit && unit !== "–" ? ` [${unit}]` : ""}`;
  };
  const edit = (key: string, id: string, value: number | null) => {
    // Values of components that are no longer in the flowsheet go with the first change.
    const kept = Object.fromEntries(Object.entries(given(key)).filter(([c]) => c !== id && components.some((x) => x.id === c)));
    const next = value === null ? kept : { ...kept, [id]: value };
    onChange({ [key]: Object.keys(next).length ? next : undefined });
  };
  return (
    <div className="flex flex-col gap-1.5">
      <span className="text-sm font-medium">{t(`unit_models.${setting.perComponent}`)}</span>
      {components.length === 0 ? <p className="text-xs text-subtle">{t("analysis.need_components")}</p> : (
        <table className="w-full table-fixed text-xs">
          <thead><tr><th className="pr-1 text-left align-bottom font-normal text-muted">{t("quantities.name")}</th>
            {setting.columns.map((c) => <th key={c.key} className="break-words pr-1 text-left align-bottom font-normal text-muted">{heading(c)}</th>)}</tr></thead>
          <tbody>
            {components.map((x) => (
              <tr key={x.id}>
                <td className="break-words pr-1">{x.name}</td>
                {setting.columns.map((c) => (
                  <td key={c.key} className="pb-1 pr-1">
                    <NumberCell label={`${heading(c)} ${x.name}`} value={given(c.key)[x.id] === undefined ? null : units.toDisplay(c.kind, given(c.key)[x.id])} className="px-1"
                      onCommit={(v) => edit(c.key, x.id, v === null ? null : units.fromDisplay(c.kind, v))} />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
