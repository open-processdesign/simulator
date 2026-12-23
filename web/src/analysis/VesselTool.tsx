import { useState } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";
import { Choice, KeyFigures, ToolLayout, useCalculation } from "./shared";

const FIELDS: [key: string, kind: string][] = [["diameter", "length"], ["length", "length"], ["design_pressure", "pressure_difference"],
  ["allowable_stress", "pressure_difference"], ["corrosion_allowance", "diameter"], ["plate_step", "diameter"], ["density", "density"]];

/** Wall thickness, allowed pressure and mass of a cylindrical vessel by ASME VIII-1 (T218). */
export function PressureVessel() {
  const { t } = useTranslation();
  const { outcome, run, ready } = useCalculation("pressure_vessel");
  const [f, setF] = useState<Record<string, number | undefined>>({ diameter: 2, length: 6, design_pressure: undefined, allowable_stress: undefined,
    corrosion_allowance: 0.003, plate_step: 0.001, density: 7850 });
  const [head, setHead] = useState("ellipsoidal");
  const [joint, setJoint] = useState("0.85");
  const missing = FIELDS.some(([key]) => f[key] === undefined);
  return (
    <ToolLayout outcome={outcome} ready={ready} blocked={missing ? t("analysis.vessel.need_inputs") : undefined}
      onRun={() => void run(null, { ...f, head, joint_efficiency: Number(joint) })}
      inputs={<>
        {FIELDS.map(([key, kind]) => (
          <QuantityField key={key} label={t(`analysis.vessel.${key}`)} name={kind} value={f[key]} onCommit={(v) => setF({ ...f, [key]: v === null ? undefined : v })} />
        ))}
        <p className="-mt-1 text-xs text-subtle">{t("analysis.vessel.stress_help")}</p>
        <Choice label={t("analysis.vessel.joint_efficiency")} value={joint} onChange={setJoint}
          options={["1", "0.85", "0.7"].map((value) => ({ value, label: t(`analysis.vessel.joints.${value.replace(".", "_")}`) }))} />
        <Choice label={t("analysis.vessel.head")} value={head} onChange={setHead}
          options={["ellipsoidal", "torispherical", "hemispherical"].map((value) => ({ value, label: t(`analysis.vessel.heads.${value}`) }))} />
        <p className="text-xs text-subtle">{t("analysis.vessel.help")}</p>
      </>}>
      {(r) => (
        <>
          <KeyFigures items={([["shell_nominal", "diameter"], ["head_nominal", "diameter"], ["shell_required", "diameter"], ["head_required", "diameter"],
            ["mawp", "pressure_difference"], ["hydrotest_pressure", "pressure_difference"], ["empty_mass", "mass", 0], ["volume", "volume", 2]] as [string, string, number?][])
            .map(([key, kind, digits]) => ({ label: t(`analysis.vessel.${key}`), kind, value: r.values![key]?.value ?? null, digits }))} />
          <p className="text-sm text-muted">{t("analysis.vessel.review")}</p>
        </>
      )}
    </ToolLayout>
  );
}
