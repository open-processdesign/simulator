import { useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { QuantityField } from "@/components/QuantityField";

/** Numbers of a form: their values and one field for each key with its unit kind; positive unless `allowed` says otherwise. */
export function useNumbers(tool: string, start: Record<string, number>) {
  const { t } = useTranslation();
  const [values, setValues] = useState(start);
  const field = (key: string, kind: string, allowed: (v: number) => boolean = (v) => v > 0) => (
    <QuantityField key={key} label={t(`analysis.${tool}.${key}`)} name={kind} value={values[key]} onCommit={(v) => v !== null && allowed(v) && setValues({ ...values, [key]: v })} />
  );
  return { values, field };
}

/** Small heading between groups of inputs. */
export function FieldHeading({ children }: { children: ReactNode }) {
  return <h3 className="mt-1 border-t border-border pt-2.5 first:mt-0 first:border-t-0 first:pt-0 text-xs font-medium text-subtle">{children}</h3>;
}
