import { useTranslation } from "react-i18next";
import { formatNumber } from "@/lib/format";
import { useUnits } from "@/units/UnitSetProvider";
import { RAMP, type Shown } from "./colours";

/** The scale of the colours: what they show, its unit, and the lowest, middle and highest value. */
export function Scale({ shown, low, high }: { shown: Shown; low: number; high: number }) {
  const { t, i18n } = useTranslation();
  const units = useUnits(), show = (v: number) => formatNumber(units.toDisplay(shown, v), i18n.resolvedLanguage, units.digits(shown));
  const values = high > low ? [low, (low + high) / 2, high] : [low];
  return (
    <figure aria-label={t("plant3d.scale_of", { what: t(`flowsheet.specs.${shown}`) })} className="w-full max-w-md text-xs">
      <figcaption className="mb-1 text-muted">{t(`flowsheet.specs.${shown}`)} [{units.unit(shown)}]</figcaption>
      <div className="h-2.5 rounded-sm" style={{ background: high > low ? `linear-gradient(to right, ${RAMP.join(", ")})` : RAMP[1] }} />
      <div className="num mt-0.5 flex justify-between">{values.map((v, k) => <span key={k}>{show(v)}</span>)}</div>
    </figure>
  );
}
