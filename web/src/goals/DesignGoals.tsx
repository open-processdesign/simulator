import { TemplateLibrary } from "@/templates/TemplateLibrary";
import { useTranslation } from "react-i18next";
import { Target } from "lucide-react";
import { Button } from "@/components/ui/button";
import { formatNumber } from "@/lib/format";
import type { Flowsheet } from "@/opd/types";
import { useDocuments } from "@/state/Documents";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { useUnits } from "@/units/UnitSetProvider";
import { GOALS, goalDocument, specValue, type DesignGoal, type GoalSpec } from "./goals";

type GoalText = { title: string; goal: string; checks: string[] };

function useGoalText() {
  const { t } = useTranslation();
  return (g: DesignGoal) => t(`goals.items.${g.id}`, { returnObjects: true }) as GoalText;
}

/** Gallery of design goals on the empty canvas (T102); opening one loads its validated example. */
export function GoalGallery() {
  const { t } = useTranslation();
  const { doc, dispatch } = useFlowsheet();
  const documents = useDocuments();
  const text = useGoalText();
  const open = (g: DesignGoal) => {
    if (doc.components.length > 0 && documents) return documents.open([goalDocument(g)]);
    if (doc.components.length > 0 && !window.confirm(t("file.confirm_replace", { name: doc.name }))) return;
    dispatch({ type: "replace", doc: goalDocument(g) });
  };
  return (
    <section aria-label={t("goals.title")} className="pointer-events-auto flex w-full flex-col gap-2 text-left">
      <h2 className="text-center text-sm font-semibold text-text">{t("goals.title")}</h2>
      <p className="text-center text-xs">{t("goals.intro")}</p>
      <TemplateLibrary open={project => {
        if (doc.components.length && documents) return documents.open([project]);
        if (!doc.components.length || window.confirm(t("file.confirm_replace", { name: doc.name }))) {
          dispatch({ type: "replace", doc: project });
        }
      }} />
      <ul className="grid grid-cols-1 gap-2 sm:grid-cols-2">
        {GOALS.map((g) => (
          <li key={g.id} className="flex flex-col gap-1 rounded-md border border-border bg-surface p-3">
            <h3 className="flex items-center gap-1.5 text-sm font-medium text-text">
              <Target aria-hidden className="size-4 shrink-0 text-accent-strong" />
              {text(g).title}
            </h3>
            <p className="flex-1 text-xs">{text(g).goal}</p>
            <Button size="sm" variant="secondary" className="self-start" aria-label={t("goals.open_named", { name: text(g).title })}
              onClick={() => open(g)}>
              {t("goals.open")}
            </Button>
          </li>
        ))}
      </ul>
    </section>
  );
}

/** Goal, key specifications (live values) and checks of the opened design goal (side panel). */
export function GoalCard({ goal, doc }: { goal: DesignGoal; doc: Flowsheet }) {
  const { t } = useTranslation();
  const text = useGoalText()(goal);
  return (
    <section aria-label={t("goals.current")} className="flex flex-col gap-2 rounded-md border border-border bg-surface p-3 text-sm">
      <p className="text-xs text-muted">{t("goals.current")}</p>
      <h2 className="flex items-center gap-1.5 font-semibold">
        <Target aria-hidden className="size-4 text-accent-strong" />
        {text.title}
      </h2>
      <p>{text.goal}</p>
      <h3 className="text-xs font-medium text-muted">{t("goals.key_specs")}</h3>
      <ul className="flex flex-col gap-0.5">
        {goal.specs.map((s, k) => <SpecLine key={k} spec={s} doc={doc} />)}
      </ul>
      <h3 className="text-xs font-medium text-muted">{t("goals.checks")}</h3>
      <ul className="list-disc pl-4">
        {text.checks.map((c) => <li key={c}>{c}</li>)}
      </ul>
    </section>
  );
}

function SpecLine({ spec, doc }: { spec: GoalSpec; doc: Flowsheet }) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const value = specValue(doc, spec);
  const name = "spec" in spec ? spec.spec : "fraction";
  const label = "spec" in spec
    ? spec.spec.startsWith("split_")
      ? t("flowsheet.split_to", { port: t(`flowsheet.ports.${spec.spec.slice(6)}`) })
      : t(`flowsheet.specs.${spec.spec}`)
    : `${t("flowsheet.conversion")}, ${t("flowsheet.reaction_n", { n: spec.reaction + 1 })}`;
  const unit = units.unit(name);
  const shown = value === undefined ? "–"
    : `${formatNumber(units.toDisplay(name, value), i18n.resolvedLanguage, units.digits(name))}${unit && unit !== "1" && unit !== "–" ? ` ${unit}` : ""}`;
  return (
    <li className="flex justify-between gap-2">
      <span><span className="num text-muted">{spec.unit}</span> {label}</span>
      <span className="num">{shown}</span>
    </li>
  );
}
