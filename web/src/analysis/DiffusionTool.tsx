import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { formatNumber } from "@/lib/format";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { Card, Choice, ToolLayout, useCalculation } from "./shared";

const ROWS: [key: string, method: string][] = [["gas_fuller", "fuller"], ["gas_chapman_enskog", "chapman_enskog"],
  ["liquid_a_in_b", "wilke_chang"], ["liquid_b_in_a", "wilke_chang"], ["liquid_vignes", "vignes"]];

/** Gas and liquid diffusion coefficients of two components, with the method and its range (T198). */
export function DiffusionTool() {
  const { t, i18n } = useTranslation();
  const { doc } = useFlowsheet();
  const { outcome, run, ready } = useCalculation("diffusion");
  const ids = doc.components.map((c) => c.id);
  const [a, setA] = useState(ids[0] ?? "");
  const [b, setB] = useState(ids[1] ?? "");
  const [temperature, setTemperature] = useState(298.15);
  const [pressure, setPressure] = useState(101325);
  const [fraction, setFraction] = useState(0.5);
  const name = (key: string, options: Record<string, string> = {}) => t(`analysis.diffusion.${key}`, options);
  const label = (id: string) => doc.components.find((c) => c.id === id)?.name ?? id;
  const options = doc.components.map((c) => ({ value: c.id, label: c.name }));
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={ids.length < 2 ? name("need_two") : a === b ? name("same") : undefined}
      onRun={() => void run(doc, { a, b, temperature, pressure, fraction_a: fraction })}
      inputs={<>
        <Choice label={name("a")} value={a} options={options} onChange={setA} />
        <Choice label={name("b")} value={b} options={options} onChange={setB} />
        <QuantityField label={name("temperature")} name="temperature" value={temperature} onCommit={(v) => v !== null && setTemperature(v)} />
        <QuantityField label={name("pressure")} name="pressure" value={pressure} onCommit={(v) => v !== null && setPressure(v)} />
        <QuantityField label={name("fraction", { name: label(a) })} name="fraction" value={fraction} onCommit={(v) => v !== null && setFraction(v)} />
        <p className="text-xs text-subtle">{name("help")}</p>
      </>}>
      {(result) => (
        <Card title={name("results")}>
          <table className="w-full text-sm">
            <thead className="border-b border-border text-xs text-muted">
              <tr><th className="px-2 py-1.5 text-left font-medium">{name("case")}</th><th className="px-2 py-1.5 text-left font-medium">{name("method")}</th>
                <th className="px-2 py-1.5 text-right font-medium">D [cm²/s]</th><th className="px-2 py-1.5 text-left font-medium">{name("range")}</th></tr>
            </thead>
            <tbody>{ROWS.filter(([key]) => result.values?.[key]).map(([key, method]) => (
              <tr key={key} className="border-b border-border last:border-b-0">
                <td className="px-2 py-1">{name(`cases.${key}`, { a: label(a), b: label(b) })}</td>
                <td className="px-2 py-1">{name(`methods.${method}`)}</td>
                <td className="num px-2 py-1 text-right">{formatNumber(result.values![key].value * 1e4, i18n.resolvedLanguage, Math.max(4, 2 - Math.floor(Math.log10(result.values![key].value * 1e4))))}</td>
                <td className="px-2 py-1 text-xs text-muted">{name(`ranges.${method}`)}</td>
              </tr>
            ))}</tbody>
          </table>
        </Card>
      )}
    </ToolLayout>
  );
}
