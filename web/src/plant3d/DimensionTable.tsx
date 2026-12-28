import { useTranslation } from "react-i18next";
import type { PlantDimension, PlantLine } from "@/engine/bootstrap";
import type { Flowsheet } from "@/opd/types";
import { formatNumber } from "@/lib/format";
import { useUnits } from "@/units/UnitSetProvider";
import type { Drawn } from "./model";

const KIND: Record<string, string> = { m: "length", m2: "area", m3: "volume" };

/** One dimension as the screen shows it: the number in the chosen units, and its unit. */
export function useDimension() {
  const { i18n } = useTranslation();
  const units = useUnits();
  return (d: PlantDimension) => {
    const kind = KIND[d.unit];
    if (!kind) return formatNumber(d.value, i18n.resolvedLanguage, 0);
    const shown = units.toDisplay(kind, d.value);
    return `${formatNumber(shown, i18n.resolvedLanguage, kind === "length" ? 2 : Math.abs(shown) < 10 ? 2 : 1)} ${units.unit(kind)}`;
  };
}

/** Name of an item: the unit with its label, and the part. */
export function useItemName(doc: Flowsheet) {
  const { t } = useTranslation();
  return (item: Drawn) => (item.role ? `${item.unit} · ${t(`plant3d.roles.${item.role}`)}` : item.unit)
    + (doc.units.find((u) => u.id === item.unit)?.label && !item.role ? ` · ${doc.units.find((u) => u.id === item.unit)!.label}` : "");
}

const COLUMNS = ["diameter", "width", "height", "length", "area", "volume"] as const;
const REST = ["active_height", "trays", "stages", "tubes", "tube_diameter"] as const;

/** Every dimension of the drawing with where it comes from; the drawing uses no others (T1541). */
export function DimensionTable({ items, doc, onSelect }: { items: Drawn[]; doc: Flowsheet; onSelect: (unit: string) => void }) {
  const { t } = useTranslation();
  const show = useDimension(), name = useItemName(doc);
  const columns = COLUMNS.filter((c) => items.some((x) => x.dimensions[c]));
  const cell = (d: PlantDimension | undefined, label?: string) => d && (
    <span key={label} title={t(`plant3d.basis.${d.basis}`)} className="block whitespace-nowrap">
      {label && <span className="font-sans text-xs text-muted">{label} </span>}<span className={d.source === "schematic" ? "text-muted" : ""}>{show(d)}</span>
      <span className={`block font-sans text-xs ${d.source === "schematic" ? "text-accent-strong" : "text-subtle"}`}>{t(`plant3d.source.${d.source}`)}</span>
    </span>
  );
  return (
    <div className="overflow-x-auto rounded-md border border-border bg-surface">
      <table aria-label={t("plant3d.table")} className="w-full text-sm">
        <thead className="border-b border-border text-xs text-muted"><tr>
          {["item", ...columns, "inside"].map((c) => <th key={c} scope="col" className={`px-3 py-1.5 font-medium ${c === "item" || c === "inside" ? "text-left" : "text-right"}`}>{t(`plant3d.columns.${c}`)}</th>)}
        </tr></thead>
        <tbody>{items.map((x) => (
          <tr key={x.id} className="border-b border-border align-top last:border-b-0">
            <th scope="row" className="px-3 py-1.5 text-left font-normal"><button type="button" className="text-left hover:text-accent-strong" onClick={() => onSelect(x.unit)}>{name(x)}</button>{x.count > 1 && <span className="num text-muted">{` × ${x.count}`}</span>}
              <span className="block text-xs text-subtle">{t(`plant3d.shapes.${x.shape}`)}</span></th>
            {columns.map((c) => <td key={c} className="num px-3 py-1.5 text-right">{cell(x.dimensions[c]) ?? "–"}</td>)}
            <td className="num px-3 py-1.5">{REST.map((r) => x.dimensions[r] && cell(x.dimensions[r], t(`plant3d.columns.${r}`)))}</td>
          </tr>
        ))}</tbody>
      </table>
    </div>
  );
}

/** Pipes with a diameter that somebody gave; of the others one sentence says that they are only drawn. */
export function LineTable({ lines, doc }: { lines: PlantLine[]; doc: Flowsheet }) {
  const { t } = useTranslation();
  const show = useDimension(), known = lines.filter((l) => l.diameter.source !== "schematic"), one = lines.find((l) => l.diameter.source === "schematic");
  if (!lines.length) return null;
  return (
    <section aria-label={t("plant3d.pipes.title")} className="text-sm">
      <h2 className="font-semibold">{t("plant3d.pipes.title")}</h2>
      {known.map((l) => <p key={l.stream}>{doc.streams.find((s) => s.id === l.stream)?.label ?? l.stream}: <span className="num">{show(l.diameter)}</span> <span className="text-xs text-subtle">{t(`plant3d.source.${l.diameter.source}`)}</span></p>)}
      {one && <p className="max-w-3xl text-muted">{t("plant3d.pipes.schematic", { count: lines.length - known.length, diameter: show(one.diameter) })}</p>}
    </section>
  );
}
