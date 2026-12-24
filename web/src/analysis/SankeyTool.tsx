import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { AnalysisResult, SankeyLink, SankeyNode } from "@/engine/bootstrap";
import { useUnits } from "@/units/UnitSetProvider";
import { Grid, useShow, useSolved } from "./CostTools";
import { NODE_WIDTH, sankeyLayout } from "./sankey";
import { Card, Choice, ToolLayout, useCalculation } from "./shared";

const COLOR: Record<SankeyLink["kind"], string> = { stream: "var(--opd-series-1)", heat: "var(--opd-series-2)", work: "var(--opd-series-4)" };

/** Streams, heat and work between the units, as wide as they are large; units with an open balance are red. */
function Chart({ nodes, links, limit, title, value }: { nodes: SankeyNode[]; links: SankeyLink[]; limit: number; title: string; value: (v: number) => string }) {
  const { t } = useTranslation();
  const [active, setActive] = useState<string | null>(null);
  const plan = sankeyLayout(nodes, links);
  const kinds = (Object.keys(COLOR) as SankeyLink["kind"][]).filter((k) => plan.links.some((l) => l.kind === k));
  const name = (n: SankeyNode) => (n.kind === "utility" ? t(`flowsheet.specs.${n.label}`, { defaultValue: n.label }) : n.id);
  return (
    <figure className="m-0 flex flex-col gap-2">
      {kinds.length > 1 && (
        <ul className="flex flex-wrap gap-x-4 text-xs text-muted" aria-hidden>
          {kinds.map((k) => <li key={k} className="flex items-center gap-1.5"><span className="inline-block h-2 w-4" style={{ background: COLOR[k], opacity: 0.5 }} />{t(`analysis.sankey.kinds.${k}`)}</li>)}
        </ul>
      )}
      <div className="overflow-x-auto">
        <svg viewBox={`0 0 ${plan.width} ${plan.height}`} style={{ minWidth: Math.min(plan.width, 1100) * 0.62, maxWidth: plan.width * 1.3 }} className="w-full" role="img" aria-label={title}>
          {plan.links.map((l) => (
            <path key={l.id} d={l.path} {...(l.back ? { fill: "none", stroke: COLOR[l.kind], strokeWidth: l.width } : { fill: COLOR[l.kind] })}
              opacity={active === l.id ? 0.75 : l.value < 0 ? 0.18 : 0.42} onMouseEnter={() => setActive(l.id)} onMouseLeave={() => setActive(null)}>
              <title>{`${l.kind === "stream" ? l.id : name(nodes.find((n) => n.id === l.id) ?? nodes[0])}: ${value(l.value)}`}</title>
            </path>
          ))}
          {plan.links.filter((l) => l.kind === "stream" && l.width >= 9).map((l) => (
            <text key={l.id} x={l.at[0]} y={l.at[1]} dy="0.32em" textAnchor="middle" fontSize={11} fill="var(--opd-text)" pointerEvents="none">{l.id}</text>
          ))}
          {plan.nodes.map((n) => {
            const open = n.relative_residual !== null && Math.abs(n.relative_residual) > limit;
            return (
              <g key={n.id}>
                <rect x={n.x} y={n.y} width={NODE_WIDTH} height={n.height} rx={2} fill={open ? "var(--opd-error)" : "var(--opd-text)"}>
                  <title>{`${n.label === n.id ? n.id : `${n.id} · ${n.label}`}: ${value(n.throughput)}`}</title>
                </rect>
                <text x={n.x + NODE_WIDTH / 2} y={n.y - 6} textAnchor="middle" fontSize={13} fill={open ? "var(--opd-error)" : "var(--opd-text)"}
                  stroke="var(--opd-surface)" strokeWidth={3} paintOrder="stroke">{name(n)}</text>
              </g>
            );
          })}
        </svg>
      </div>
    </figure>
  );
}

/** Rounding noise beside `scale` as a plain zero. */
const tidy = (v: number | undefined, scale: number) => (v !== undefined && Math.abs(v) < 1e-7 * scale ? 0 : v);

/** Mass, one component or energy through the solved flowsheet, with the balance of every unit (T260). */
export function SankeyTool() {
  const { t } = useTranslation();
  const units = useUnits();
  const show = useShow();
  const { document, blocked } = useSolved();
  const { outcome, run, ready } = useCalculation("sankey");
  const [mode, setMode] = useState<"mass" | "component" | "energy">("mass");
  const [picked, setPicked] = useState("");
  const component = document.components.some((c) => c.id === picked) ? picked : document.components[0]?.id ?? "";
  const name = (key: string) => t(`analysis.sankey.${key}`);
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={blocked ?? (mode === "component" && !component ? name("need_component") : undefined)}
      onRun={() => void run(document, { mode, ...(mode === "component" ? { component } : {}) })}
      inputs={<>
        <Choice label={name("mode")} value={mode} onChange={(v) => setMode(v as "mass")}
          options={["mass", "component", "energy"].map((value) => ({ value, label: name(`modes.${value}`) }))} />
        {mode === "component" && <Choice label={name("component")} value={component} onChange={setPicked}
          options={document.components.map((c) => ({ value: c.id, label: c.name }))} />}
        <p className="text-xs text-subtle">{name(mode === "energy" ? "help_energy" : "help")}</p>
      </>}>
      {(result) => <Answer {...result} shown={units} show={show} />}
    </ToolLayout>
  );
}

function Answer({ nodes, links = [], mode, limit = 0, shown, show }: AnalysisResult & { shown: ReturnType<typeof useUnits>; show: ReturnType<typeof useShow> }) {
  const { t } = useTranslation();
  const name = (key: string) => t(`analysis.sankey.${key}`);
  const graph = (nodes ?? []) as unknown as SankeyNode[];
  const kind = mode === "energy" ? "power" : "mass_flow";
  const unit = shown.unit(kind);
  return (
    <>
      <Card title={name("chart")}>
        <Chart nodes={graph} links={links} limit={limit} title={name("chart")} value={(v) => `${show(kind, v)} ${unit}`} />
      </Card>
      <Card title={name("balances")}>
        <Grid headers={[name("unit"), name("state"), `${name("throughput")} [${unit}]`, `${name(mode === "component" ? "generation" : "residual")} [${unit}]`, `${name("relative")} [%]`]}
          rows={graph.filter((n) => n.kind === "unit").map((n) => ({ key: n.id, cells: [n.label === n.id ? n.id : `${n.id} · ${n.label}`,
            name(n.relative_residual === null ? "reacts" : Math.abs(n.relative_residual) > limit ? "open" : "closed"), show(kind, n.throughput),
            show(kind, tidy((mode === "component" ? n.generation : n.residual) ?? undefined, n.throughput)), show("number", tidy(n.relative_residual === null ? undefined : 100 * n.relative_residual, 500), 4)] }))} />
      </Card>
    </>
  );
}
