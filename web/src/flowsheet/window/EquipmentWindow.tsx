import { useEffect, useRef, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { EngineIssue } from "@/engine/bootstrap";
import { usePhone } from "@/lib/useCompact";
import type { Unit } from "@/opd/types";
import { UnitResultList, unitSteps } from "@/results/UnitResults";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import type { SettingsTab } from "@/state/SelectionProvider";
import { symbolKey } from "../icons";
import { SymbolChoice } from "../SymbolPicker";
import { issueText } from "../SidePanel";
import { issuesForUnit } from "../useIssues";
import { MainResults } from "./MainResults";
import { PortDrawing } from "./PortDrawing";
import { findField, unitTodo, type Todo } from "./status";
import { StatusBar } from "./StatusBar";
import { Sections, WindowFrame } from "./WindowFrame";

const touch = () => typeof matchMedia === "function" && matchMedia("(pointer: coarse)").matches;

/**
 * Input window of any equipment (T1454). Three sections: the inputs with the connections and the main
 * results, all results, and sizing with everything else. What a type needs comes in as `inputs` and
 * `more`; the frame, the drawing and the line that says what is missing are the same for all.
 */
export function EquipmentWindow({ unit, issues, tab, onTab, onClose, inputs, more }: {
  unit: Unit; issues: EngineIssue[] | null; tab: SettingsTab | undefined; onTab: (tab: SettingsTab) => void; onClose: () => void;
  inputs: ReactNode; more: ReactNode;
}) {
  const { t } = useTranslation();
  const { doc, readOnly } = useFlowsheet();
  const { run, stale } = useRun();
  const phone = usePhone();
  const root = useRef<HTMLDivElement>(null);
  const drawing = useRef<HTMLDivElement>(null);
  const results = run.state === "done" && !stale ? run.results : null;
  const values = results?.units[unit.id];
  const todo = unitTodo(t, unit, doc, issues);
  const warnings = issues ? issuesForUnit(unit.id, doc, issues).filter((i) => i.severity !== "error") : [];
  const shown = tab === "drawing" ? "specific" : tab ?? "inputs";
  const note = stale ? t("results.stale") : t("equipment_window.after_run");

  const [wanted, setWanted] = useState<Todo | null>(null);
  // The section with the field is turned to first; the field takes the cursor once it can be seen.
  const go = (item: Todo) => {
    const found = root.current && findField(root.current, item);
    const section = found?.closest<HTMLElement>("[data-section]")?.dataset.section as SettingsTab | undefined;
    if (section && section !== shown) onTab(section);
    setWanted({ ...item });
  };
  useEffect(() => {
    const field = wanted && root.current && findField(root.current, wanted);
    field?.scrollIntoView?.({ block: "center" });
    field?.focus({ preventScroll: true });
  }, [wanted]);
  useEffect(() => {
    root.current?.focus();
    if (!tab && todo[0] && !phone && !touch()) setWanted(todo[0]);
  }, [unit.id]); // eslint-disable-line react-hooks/exhaustive-deps -- once per opening: typing must not move the cursor
  useEffect(() => { if (tab === "drawing") drawing.current?.scrollIntoView?.({ block: "nearest" }); }, [tab]);

  const section = (key: SettingsTab, content: ReactNode) => (
    <div key={key} role="tabpanel" data-section={key} hidden={key !== shown} className={key === shown ? "flex flex-col gap-3" : "hidden"}>{content}</div>
  );
  return (
    <WindowFrame ref={root} label={t("settings.title", { id: unit.id })} title={unit.id} subtitle={[t(`units.${unit.type}`), unit.label].filter(Boolean).join(" · ")} onClose={onClose}
      tabs={<Sections shown={shown} onShow={onTab} of={[{ key: "inputs", name: t("panel.inputs") }, { key: "results", name: t("panel.results") }, { key: "specific", name: t("equipment_window.sizing") }]} />}
      bar={<StatusBar todo={todo} onGo={go} />}>
      {section("inputs", <>
        <PortDrawing unit={unit} symbol={symbolKey(unit, values, doc.layout?.[unit.id]?.symbol)} onDrawing={() => onTab("drawing")} />
        <fieldset disabled={readOnly} className="m-0 flex min-w-0 flex-col gap-3 border-0 p-0">{inputs}</fieldset>
        {warnings.length > 0 && <ul className="text-sm text-warn-text">{warnings.map((i, k) => <li key={k}>{issueText(t, i)}</li>)}</ul>}
        <MainResults values={values} entered={Object.keys(unit.specs ?? {})} note={note} />
      </>)}
      {section("results", values && Object.keys(values).length > 0
        ? <div className="rounded-md border border-border bg-surface p-3"><UnitResultList values={values} steps={unitSteps(doc, results, unit.id)} /></div>
        : <p className="text-sm text-muted">{note}</p>)}
      {section("specific", <fieldset disabled={readOnly} className="m-0 flex min-w-0 flex-col gap-3 border-0 p-0">
        {more}
        <div ref={drawing} className="rounded-md border border-border bg-surface"><SymbolChoice unit={unit} /></div>
      </fieldset>)}
    </WindowFrame>
  );
}
