import { useTranslation } from "react-i18next";
import { Grid } from "@/analysis/CostTools";
import type { ErrorLine } from "./types";

/** Words and numbers of the error statistics. */
export function useErrorWords() {
  const { t, i18n } = useTranslation();
  const number = (v: number) => v.toLocaleString(i18n.resolvedLanguage, { maximumSignificantDigits: 2 });
  const size = (x: Pick<ErrorLine, "scale">, v: number | null | undefined) => (v === null || v === undefined ? "–"
    : x.scale === "relative" ? `${number(100 * v)} %` : x.scale === "K" ? `${number(v)} K` : number(v));
  const method = (name: string) => (i18n.exists(`thermo.packages.${name}.name`) ? t(`thermo.packages.${name}.name`) : t(`evidence.errors.methods.${name}`));
  const points = (x: ErrorLine) => [String(x.points), x.without_value > 0 && t("evidence.errors.without_value", { count: x.without_value }),
    x.near_zero > 0 && t("evidence.errors.near_zero", { count: x.near_zero })].filter(Boolean).join(", ");
  return { size, method, points };
}

/** One line per quantity, method and kind of evidence; the kinds are never added up (T1403). */
export function ErrorTable({ lines }: { lines: ErrorLine[] }) {
  const { t } = useTranslation();
  const words = useErrorWords();
  return (
    <>
      <Grid headers={["quantity", "method", "field", "evidence", "points", "mean", "rms", "bias", "largest"].map((k) => t(`evidence.errors.${k}`))}
        rows={lines.map((x) => ({ key: [x.group, x.quantity, x.method, x.evidence].join("|"), cells: [
          t(`evidence.errors.quantities.${x.quantity}`), words.method(x.method), t(`evidence.errors.groups.${x.group}`), t(`analysis.validation.kinds.${x.evidence}`),
          words.points(x), words.size(x, x.mean_absolute), words.size(x, x.root_mean_square), words.size(x, x.bias), words.size(x, x.largest?.error)] }))} />
      <p className="text-xs text-subtle">{t("evidence.errors.help")}</p>
    </>
  );
}
