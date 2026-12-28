import { useTranslation } from "react-i18next";
import { X } from "lucide-react";
import type { PlantLine } from "@/engine/bootstrap";
import type { Flowsheet } from "@/opd/types";
import { StreamTable } from "@/results/StreamTable";
import { UnitResultList, unitSteps } from "@/results/UnitResults";
import type { RunResults } from "@/state/RunProvider";
import { showOnCanvas, useSelection } from "@/state/SelectionProvider";
import { useDimension, useItemName } from "./DimensionTable";
import type { Drawn } from "./model";
import type { Pick } from "./viewer";

/** What is known about the selected unit or stream, from the same lists as the tables of the results. */
export function Inspector({ selected, items, lines, doc, results, onClose }: {
  selected: NonNullable<Pick>; items: Drawn[]; lines: PlantLine[]; doc: Flowsheet; results: RunResults | null; onClose: () => void;
}) {
  const { t } = useTranslation();
  const { setSelection } = useSelection();
  const show = useDimension(), name = useItemName(doc);
  const { kind, id } = selected, stream = doc.streams.find((s) => s.id === id), line = lines.find((l) => l.stream === id);
  const parts = kind === "unit" ? items.filter((x) => x.unit === id) : [];
  const dimension = (label: string, d: Drawn["dimensions"][string]) => (
    <div key={label} className="border-t border-border py-1 first:border-t-0">
      <dt className="flex justify-between gap-3"><span className="text-muted">{t(`plant3d.columns.${label}`)}</span><span className="num">{show(d)}</span></dt>
      <dd className="text-xs text-subtle"><span className={d.source === "schematic" ? "text-accent-strong" : ""}>{t(`plant3d.source.${d.source}`)}</span>{" · "}{t(`plant3d.basis.${d.basis}`)}</dd>
    </div>
  );
  return (
    <section aria-label={t("plant3d.selected")} className="flex max-h-[66vh] w-full shrink-0 flex-col gap-3 overflow-y-auto rounded-md border border-border bg-surface p-3 text-sm lg:w-72">
      <div className="flex items-start gap-2">
        <h2 className="min-w-0 flex-1 font-semibold">{kind === "unit" ? (parts[0] ? name(parts[0]) : id) : (stream?.label ? `${id} · ${stream.label}` : id)}
          {kind === "unit" && <span className="block text-xs font-normal text-muted">{t(`units.${doc.units.find((u) => u.id === id)?.type ?? ""}`, { defaultValue: "" })}</span>}</h2>
        <button type="button" aria-label={t("plant3d.close")} className="rounded-sm p-1 text-muted hover:text-text" onClick={onClose}><X aria-hidden className="size-4" /></button>
      </div>
      {kind === "unit" && results?.units[id] && <UnitResultList values={results.units[id]} steps={unitSteps(doc, results, id)} />}
      {kind === "stream" && results && stream && <StreamTable results={results} doc={{ ...doc, streams: [stream] }} compact />}
      {parts.map((x) => <div key={x.id}>{parts.length > 1 && <h3 className="text-xs font-semibold">{x.role ? t(`plant3d.roles.${x.role}`) : t(`plant3d.shapes.${x.shape}`)}{x.count > 1 && ` × ${x.count}`}</h3>}
        <dl>{Object.entries(x.dimensions).map(([label, d]) => dimension(label, d))}</dl></div>)}
      {kind === "stream" && line && <dl>{dimension("diameter", line.diameter)}</dl>}
      <button type="button" className="self-start text-xs text-accent-strong hover:underline" onClick={() => showOnCanvas(setSelection, selected)}>{t("plant3d.on_flowsheet")}</button>
    </section>
  );
}
