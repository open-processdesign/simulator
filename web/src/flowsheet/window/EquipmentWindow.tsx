import { useEffect, useLayoutEffect, useRef, useState, type ComponentType, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { EngineIssue } from "@/engine/bootstrap";
import { usePhone } from "@/lib/useCompact";
import type { Unit } from "@/opd/types";
import { ProfileCharts } from "@/results/ProfileChart";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useRun } from "@/state/RunProvider";
import type { SettingsTab } from "@/state/SelectionProvider";
import { symbolKey } from "../icons";
import { SymbolChoice } from "../SymbolPicker";
import { FeedWindow } from "../FeedWindow";
import { TagField, UnitInputs, UnitSpecific, hasSizing, issueText } from "../SidePanel";
import { UnitHints } from "../UnitHints";
import { issuesForUnit } from "../useIssues";
import { ColumnInputs, ShortcutInputs } from "./ColumnInputs";
import { ExchangerInputs } from "./ExchangerInputs";
import { PortDrawing } from "./PortDrawing";
import { MainResults, ResultRows, solvedValues } from "./ResultRows";
import { findField, unitTodo, type Todo } from "./status";
import { StatusBar } from "./StatusBar";
import { WindowCost } from "./WindowCost";
import { Sections, WindowFrame } from "./WindowFrame";

/** Types with a table of their own; here and not in the side panel, which loads with the start of the site. */
const OWN_INPUTS: Record<string, ComponentType<{ unit: Unit }> | undefined> = {
  heat_exchanger: ExchangerInputs, shortcut_column: ShortcutInputs, distillation_column: ColumnInputs,
};

const touch = () => typeof matchMedia === "function" && matchMedia("(pointer: coarse)").matches;

/**
 * Window of any equipment (T1454), with three sections: the connections, the inputs and the main
 * results; all results; sizing with everything else. The line at the bottom says what is missing and
 * leads there. It opens with the cursor in the first missing input (T1309).
 */
export function EquipmentWindow({ unit, issues, tab, onTab, onClose }: {
  unit: Unit; issues: EngineIssue[] | null; tab: SettingsTab | undefined; onTab: (tab: SettingsTab) => void; onClose: () => void;
}) {
  const { t } = useTranslation();
  const { doc, readOnly } = useFlowsheet();
  const { run, stale } = useRun();
  const phone = usePhone();
  const root = useRef<HTMLDivElement>(null);
  const drawing = useRef<HTMLDivElement>(null);
  const results = run.state === "done" && !stale ? run.results : null;
  const values = results?.units[unit.id];
  const profile = results?.profiles?.[unit.id];
  const streamId = unit.type === "feed" ? doc.streams.find((s) => s.from.unit === unit.id)?.id
    : unit.type === "product" ? doc.streams.find((s) => s.to.unit === unit.id)?.id : undefined;
  const feed = unit.type === "feed" && !doc.assignment; // its table shows the solved stream itself
  const Own = OWN_INPUTS[unit.type];
  const equipment = unit.type !== "feed" && unit.type !== "product";
  const todo = unitTodo(t, unit, doc, issues);
  const warnings = issues ? issuesForUnit(unit.id, doc, issues).filter((i) => i.severity !== "error") : [];
  const shown = tab === "drawing" ? "specific" : tab ?? "inputs";

  const [wanted, setWanted] = useState<Todo | null>(null);
  // The section with the field is turned to first; the field takes the cursor once it can be seen.
  const go = (item: Todo) => {
    if (item.method) { window.location.hash = "#/thermo"; return; }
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
    const fields = todo.flatMap((item) => item.fields);
    if (!tab && fields.length && !phone && !touch()) setWanted({ text: "", fields });
  }, [unit.id]); // eslint-disable-line react-hooks/exhaustive-deps -- once per opening: typing must not move the cursor
  useEffect(() => { if (tab === "drawing") drawing.current?.scrollIntoView?.({ block: "nearest" }); }, [tab]);

  // A calculated value stands once: what an open input shows in grey is not repeated below the inputs.
  const [grey, setGrey] = useState("");
  useLayoutEffect(() => {
    const open = root.current?.querySelectorAll<HTMLInputElement>('[data-section="inputs"] input[data-calculated]') ?? [];
    setGrey([...open].map((field) => field.dataset.field).join(" "));
  });

  const section = (key: SettingsTab, content: ReactNode) => (
    <div key={key} role="tabpanel" data-section={key} hidden={key !== shown} className={key === shown ? "flex flex-col gap-3" : "hidden"}>{content}</div>
  );
  return (
    <WindowFrame ref={root} label={t("settings.title", { id: unit.id })} title={unit.id} subtitle={[t(`units.${unit.type}`), unit.label].filter(Boolean).join(" · ")} onClose={onClose}
      tabs={<Sections shown={shown} onShow={onTab} of={[{ key: "inputs", name: t("panel.inputs") }, { key: "results", name: t("panel.results") }, { key: "specific", name: t("equipment_window.sizing") }]} />}
      bar={<StatusBar todo={todo} onGo={go} />}>
      {section("inputs", <>
        <PortDrawing unit={unit} symbol={symbolKey(unit, values, doc.layout?.[unit.id]?.symbol)} onDrawing={() => onTab("drawing")} />
        <fieldset disabled={readOnly} className="m-0 flex min-w-0 flex-col gap-3 border-0 p-0">
          {feed ? <FeedWindow unit={unit} plantResult={streamId ? results?.streams[streamId] : undefined} /> : <UnitInputs unit={unit} row own={Own && <Own unit={unit} />} />}
        </fieldset>
        {warnings.length > 0 && <ul data-issues className="text-sm text-warn-text">{warnings.map((i, k) => <li key={k}>{issueText(t, i)}</li>)}</ul>}
        {!feed && <MainResults values={solvedValues(doc, results, unit.id, streamId).filter(([name]) => !unit.specs?.[name] && !grey.split(" ").includes(name))} />}
      </>)}
      {section("results", <>
        <ResultRows results={results} unitId={unit.id} streamId={streamId} />
        {profile && shown === "results" && <ProfileCharts unitId={unit.id} profile={profile} doc={doc} />}
      </>)}
      {section("specific", <>
        <fieldset disabled={readOnly} className="m-0 flex min-w-0 flex-col gap-3 border-0 p-0">
          <TagField key={unit.id} unit={unit} />
          {hasSizing(unit.type) && <UnitSpecific unit={unit} section="sizing" />}
        </fieldset>
        {equipment && <WindowCost key={unit.id} unitId={unit.id} results={results} />}
        <UnitHints type={unit.type} />
        <fieldset disabled={readOnly} className="m-0 min-w-0 border-0 p-0">
          <div ref={drawing} className="rounded-md border border-border bg-surface"><SymbolChoice unit={unit} /></div>
        </fieldset>
      </>)}
    </WindowFrame>
  );
}
