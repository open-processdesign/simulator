import { useTranslation } from "react-i18next";
import type { Flowsheet } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { instrumentTable } from "./lists";
import { ListTable } from "./ListTable";

/** Instrument list (T283): what the P&ID holds, with the solved value of instruments on streams. */
export function InstrumentList({ doc, results }: { doc: Flowsheet; results: RunResults | null }) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  return (
    <div className="flex flex-col gap-3">
      <ListTable list={instrumentTable(doc, results, t, units, i18n.resolvedLanguage)} doc={doc} title={t("results.sections.instruments.title")} file="instrument-list" />
      <p className="max-w-3xl text-xs text-subtle">{t("pid.note")}</p>
    </div>
  );
}
