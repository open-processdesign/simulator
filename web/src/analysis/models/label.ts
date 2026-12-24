import { useTranslation } from "react-i18next";

/** The part of a key after its last dot. */
export const last = (key: string) => key.slice(key.lastIndexOf(".") + 1);

/** Label of a key: the tool's own text, or else the shared name of the quantity. */
export function useLabel(tool: string) {
  const { t } = useTranslation();
  return (key: string): string => t([`analysis.${tool}.${key}`, `analysis.${tool}.${last(key)}`, `quantities.${last(key)}`]);
}
