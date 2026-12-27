import { FileText, FileType } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { useExports } from "@/components/useExports";
import type { Flowsheet } from "@/opd/types";
import { availableParts, type PartKey } from "@/report/parts";
import type { RunResults } from "@/state/RunProvider";
import { setWorkspace, useWorkspace } from "@/state/workspace";
import { MarginFields } from "./DocumentsSection";

/** Where the name of each part already stands in the app. */
const TITLES: Record<PartKey, string> = {
  components: "report.components", flowsheet: "report.flowsheet", pid: "report.pid", streams: "results.stream_table", units: "results.unit_results",
  balance: "balance.title", evidence: "results.sections.evidence.title", equipment: "results.sections.equipment.title", lines: "results.sections.lines.title",
  instruments: "results.sections.instruments.title", materials: "analysis.material_schedule.title", calculations: "results.sections.steps.title",
  advice: "results.sections.advice.title", issues: "results.messages",
};

/** Design report (T285): choose the parts, then save it as PDF or Word. */
export function DesignReport({ doc, results }: { doc: Flowsheet; results: RunResults }) {
  const { t } = useTranslation();
  const { hiddenParts } = useWorkspace();
  const exports = useExports();
  const [error, setError] = useState("");
  const available = availableParts(doc, results);
  // The messages say what is uncertain in the run, so they cannot be left out.
  const parts = available.filter((key) => key === "issues" || !hiddenParts.includes(key));
  const toggle = (key: PartKey) => setWorkspace({ hiddenParts: hiddenParts.includes(key) ? hiddenParts.filter((k) => k !== key) : [...hiddenParts, key] });
  const make = (format: "pdf" | "docx") => {
    setError("");
    exports?.design(format, parts).catch((e: unknown) => setError(t("report.failed", { error: e instanceof Error ? e.message : String(e) })));
  };
  return (
    <div className="flex max-w-3xl flex-col gap-5">
      <fieldset>
        <legend className="text-sm font-medium">{t("report.parts")}</legend>
        <div className="mt-2 grid gap-x-4 gap-y-2 sm:grid-cols-2 lg:grid-cols-3">
          {available.map((key) => (
            <label key={key} className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={parts.includes(key)} disabled={key === "issues"} onChange={() => toggle(key)} className="accent-[var(--opd-accent)]" />
              {t(TITLES[key])}
            </label>
          ))}
        </div>
      </fieldset>
      {(parts.includes("equipment") || parts.includes("lines")) && <MarginFields />}
      <div className="flex flex-wrap gap-2">
        <Button type="button" disabled={!exports} onClick={() => make("pdf")}><FileText aria-hidden />{t("report.pdf")}</Button>
        <Button type="button" variant="secondary" disabled={!exports} onClick={() => make("docx")}><FileType aria-hidden />{t("report.docx")}</Button>
      </div>
      {error && <p role="alert" className="text-sm text-error">{error}</p>}
    </div>
  );
}
