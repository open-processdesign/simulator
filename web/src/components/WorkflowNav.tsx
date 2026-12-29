import { useTranslation } from "react-i18next";
import { ChartSpline, FlaskConical, Network, TableProperties, Thermometer } from "lucide-react";
import { cn } from "@/lib/utils";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { STEPS, type Step } from "@/steps";

const ICON = { flowsheet: Network, components: FlaskConical, thermo: Thermometer, results: TableProperties, analysis: ChartSpline };

/**
 * The views of a case (T104): the canvas is home, the others are one click away. A list or a strip of
 * icons at the foot of the left pane (T170); a row in narrow windows, which have no left pane; and the
 * bar at the foot of a phone (T172).
 */
export function WorkflowNav({ current, onChange, layout }: {
  current: Step;
  onChange: (step: Step) => void;
  layout: "list" | "rail" | "row" | "phone";
}) {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const badge: Partial<Record<Step, string>> = {
    components: String(doc.components.length),
    thermo: doc.thermo.package,
  };
  const row = layout === "row";

  if (layout === "phone") {
    return (
      <nav aria-label={t("shell.steps_label")} className="phone-nav">
        {STEPS.map((step) => {
          const Icon = ICON[step];
          return (
            <a key={step} href={`#/${step}`} data-tour={step} aria-current={step === current ? "page" : undefined} onClick={() => onChange(step)}>
              <Icon aria-hidden className="size-5" /><span>{t(`steps.${step}`)}</span>
            </a>
          );
        })}
      </nav>
    );
  }

  return (
    <nav aria-label={t("shell.steps_label")} className={cn("shrink-0", row ? "ribbon-workflow h-full" : "border-t border-border-strong bg-surface-muted")}>
      <ol className={cn("flex", row ? "h-full items-stretch" : "flex-col py-1")}>
        {STEPS.map((step) => {
          const Icon = ICON[step];
          const active = step === current;
          return (
            <li key={step}>
              <a
                href={`#/${step}`}
                data-tour={step}
                aria-current={active ? "page" : undefined}
                aria-label={layout === "rail" ? t(`steps.${step}`) : undefined}
                title={layout === "rail" || row ? t(`steps.${step}`) : undefined}
                onClick={() => onChange(step)}
                className={cn("flex items-center gap-2 whitespace-nowrap text-sm no-underline",
                  row ? "h-full border-b-2 px-2.5" : "h-8 border-l-[3px]", layout === "list" && "px-3", layout === "rail" && "justify-center pr-[3px]",
                  row
                    ? active ? "border-chrome-accent bg-chrome-raised font-medium text-chrome-text" : "border-transparent text-chrome-muted hover:text-chrome-text"
                    : active ? "border-accent bg-accent-soft font-medium text-text" : "border-transparent text-text hover:bg-surface")}
              >
                <Icon aria-hidden className={cn("size-4 shrink-0", !row && (active ? "text-accent-strong" : "text-muted"))} />
                {row ? <span>{t(`steps.${step}`)}</span> : layout !== "rail" && t(`steps.${step}`)}
                {layout === "list" && badge[step] && <span className="num ml-auto text-xs text-muted">{badge[step]}</span>}
              </a>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
