import { useState } from "react";
import { useTranslation } from "react-i18next";
import { NumberCell } from "@/components/NumberCell";
import { QuantityField } from "@/components/QuantityField";
import { Button } from "@/components/ui/button";
import { MATERIAL_PARTS, MATERIAL_STATUS, type MaterialRow, type NodeRef } from "@/safety/record";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { Records } from "./ChemicalSafety";
import { Grid, useShow, useSolved } from "./CostTools";
import { Badge, CheckMessages, DateField, SelectField, TextField, nodeKey, useCheck, useNodes } from "./SafetyFields";
import { Card } from "./shared";

interface Service { temperature_max: number | null; pressure_max: number | null; components: string[]; phases: string[] }
interface Answer {
  solved: boolean;
  rows: (Required<Pick<MaterialRow, "node" | "part" | "material" | "grade" | "status" | "design_temperature" | "design_pressure" | "corrosion_allowance" | "reference">> & { service: Service | null })[];
  open_points: { check: string; node: NodeRef; service?: number }[];
}

const NUMBERS = ["corrosion_allowance", "design_temperature", "design_pressure"] as const;
const complete = (r: MaterialRow) => r.material.trim() !== "" && NUMBERS.every((key) => r[key] !== undefined);

/** Materials of the units and pipes with their operating conditions and sources (T284). */
export function MaterialSchedule() {
  const { t } = useTranslation();
  const { doc, dispatch, readOnly } = useFlowsheet();
  const { document } = useSolved();
  const units = useUnits();
  const show = useShow();
  const nodes = useNodes(doc).filter(({ node }) => node.kind === "stream" || !["feed", "product"].includes(doc.units.find((u) => u.id === node.id)!.type));
  const [picked, setPicked] = useState("");
  const [part, setPart] = useState<MaterialRow["part"]>("shell");
  const [open, setOpen] = useState<number | null>(null);
  const rows = doc.safety?.materials ?? [];
  const name = (key: string, values: Record<string, unknown> = {}) => t(`analysis.material_schedule.${key}`, values);
  const save = (materials: MaterialRow[]) => dispatch({ type: "set_safety", input: { materials } });
  const target = nodes.find((n) => nodeKey(n.node) === picked) ?? nodes[0];
  const answer = useCheck("material_schedule", { units: document.units, streams: document.streams, results: document.results }, target ? { rows: rows.filter(complete) } : null);
  const result = answer.result?.ok ? (answer.result as unknown as Answer) : undefined;
  const byId = (id: string) => doc.components.find((c) => c.id === id)?.name ?? id;
  if (!target) return <p className="text-sm text-muted">{t("flowsheet.empty_canvas")}</p>;
  const withUnit = (kind: string, value: number | null | undefined) => (value === null || value === undefined ? "–" : `${show(kind, value)} ${units.unit(kind)}`);
  const head = (key: string, kind: string) => `${name(key)} [${units.unit(kind)}]`;
  const text = (value: string) => <span className="block text-left font-sans">{value}</span>;
  const last = rows[rows.length - 1];
  const add = () => {
    save([...rows, { node: target.node, part, material: "", grade: "", status: "proposed",
      // The next line usually comes from the same standard.
      reference: { document: last?.reference.document ?? "", edition: last?.reference.edition ?? "", clause: "", page: "" } }]);
    setOpen(rows.length);
  };
  return (
    <div className="flex max-w-6xl flex-col gap-4">
      <div className="flex flex-wrap items-end gap-3">
        <div className="w-64 max-w-full"><SelectField label={name("of")} value={nodeKey(target.node)} options={nodes.map((n) => ({ value: nodeKey(n.node), label: n.label }))} onChange={setPicked} /></div>
        <div className="w-40"><SelectField label={name("part")} value={part} options={MATERIAL_PARTS.map((value) => ({ value, label: name(`parts.${value}`) }))} onChange={(v) => setPart(v as MaterialRow["part"])} /></div>
        <Button type="button" disabled={readOnly} onClick={add}>{name("add")}</Button>
      </div>
      <CheckMessages answer={answer} />
      {result && !result.solved && <p className="text-sm text-muted">{name("unsolved")}</p>}
      {result && result.rows.length > 0 && (
        <Card title={name("table")}>
          <Grid headers={[name("of"), name("part"), name("material"), head("design_temperature", "temperature"), head("design_pressure", "pressure"), name("corrosion_allowance"), head("service", "temperature"), head("service", "pressure"), name("contents"), name("reference"), name("status")]}
            rows={result.rows.map((r, k) => ({ key: String(k), cells: [r.node.id, text(name(`parts.${r.part}`)), text([r.material, r.grade].filter(Boolean).join(" ")),
              show("temperature", r.design_temperature), show("pressure", r.design_pressure), show("dimensionless", r.corrosion_allowance * 1000, 1),
              show("temperature", r.service?.temperature_max ?? undefined), show("pressure", r.service?.pressure_max ?? undefined),
              text(r.service ? [r.service.components.map(byId).join(", "), r.service.phases.map((p) => name(`phases.${p}`)).join(", ")].filter(Boolean).join(" · ") : "–"),
              text([r.reference.document, r.reference.edition, r.reference.clause, r.reference.page].filter(Boolean).join(", ") || "–"),
              <Badge key="s" tone={r.status === "approved" ? "ok" : "plain"}>{name(`statuses.${r.status}`)}</Badge>] }))} />
        </Card>
      )}
      {result && (
        <Card title={name("open")}>
          {result.open_points.length === 0 ? <p className="text-sm text-ok">{name("none_open")}</p> : (
            <ul className="list-disc pl-5 text-sm">
              {result.open_points.map((p, k) => <li key={k}>{name(`checks.${p.check}`, { id: p.node.id, service: withUnit(p.check.startsWith("design_pressure") ? "pressure" : "temperature", p.service) })}</li>)}
            </ul>
          )}
        </Card>
      )}
      {rows.length > 0 && (
        <Card title={name("entries")}>
          <Records rows={rows} complete={complete} disabled={readOnly} onChange={save} open={open} setOpen={setOpen}
            title={(r) => [r.node.id, name(`parts.${r.part}`), [r.material, r.grade].filter(Boolean).join(" ")].filter(Boolean).join(" · ")}>
            {(r, set) => <>
              {(["material", "grade", "lining_or_coating"] as const).map((key) => <TextField key={key} label={name(key)} value={r[key] ?? ""} disabled={readOnly} onCommit={(v) => set({ [key]: v })} />)}
              <label className="flex flex-col gap-1 text-xs text-muted">{name("corrosion_allowance")}
                <NumberCell label={name("corrosion_allowance")} value={r.corrosion_allowance === undefined ? null : r.corrosion_allowance * 1000} onCommit={(v) => !readOnly && (v === null || v >= 0) && set({ corrosion_allowance: v === null ? undefined : v / 1000 })} />
              </label>
              {(["design_temperature", "design_pressure"] as const).map((key) => (
                <div key={key} className="sm:col-span-2"><QuantityField label={name(key)} name={key === "design_pressure" ? "pressure" : "temperature"} value={r[key]} disabled={readOnly}
                  onCommit={(v) => (v === null || v > 0) && set({ [key]: v ?? undefined })} /></div>
              ))}
              {(["document", "edition", "clause", "page"] as const).map((key) => <TextField key={key} label={name(key)} value={r.reference[key]} disabled={readOnly} onCommit={(v) => set({ reference: { ...r.reference, [key]: v } })} />)}
              <SelectField label={name("status")} value={r.status} disabled={readOnly} options={MATERIAL_STATUS.map((value) => ({ value, label: name(`statuses.${value}`) }))} onChange={(v) => set({ status: v as MaterialRow["status"] })} />
              <TextField label={name("name")} value={r.name ?? ""} disabled={readOnly} onCommit={(v) => set({ name: v })} />
              <DateField label={name("date")} value={r.date ?? ""} disabled={readOnly} onChange={(v) => set({ date: v || null })} />
            </>}
          </Records>
        </Card>
      )}
      <p className="text-xs text-subtle">{name("help")}</p>
    </div>
  );
}
