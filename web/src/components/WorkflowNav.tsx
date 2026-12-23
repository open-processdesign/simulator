import { useTranslation } from "react-i18next";
import { Network, FlaskConical, Thermometer, TableProperties, ChartSpline } from "lucide-react";
import { cn } from "@/lib/utils";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { STEPS, type Step } from "@/steps";

interface WorkflowNavProps {
  current: Step;
  onChange: (step: Step) => void;
}

/**
 * Flowsheet · Components · Thermodynamics · Results (T104). The canvas is home; the other
 * views are one click away. The current view is the only element in the accent colour.
 */
export function WorkflowNav({ current, onChange }: WorkflowNavProps) {
  const { t } = useTranslation();
  const { doc } = useFlowsheet();
  const badge: Partial<Record<Step, string>> = {
    components: String(doc.components.length),
    thermo: doc.thermo.package,
  };

  return (
    <nav aria-label={t("shell.steps_label")} className="h-full">
      <ol className="flex h-full items-stretch">
        {STEPS.map((step) => {
          const Icon = { flowsheet: Network, components: FlaskConical, thermo: Thermometer, results: TableProperties, analysis: ChartSpline }[step];
          const active = step === current;
          return (
            <li key={step}>
              <a
                href={`#/${step}`}
                data-tour={step}
                aria-current={active ? "page" : undefined}
                onClick={() => onChange(step)}
                className={cn(
                  "flex h-full items-center gap-1.5 whitespace-nowrap border-b-2 px-2 text-sm no-underline transition-colors lg:px-3",
                  active
                    ? "border-chrome-accent bg-chrome-raised font-medium text-chrome-text"
                    : "border-transparent text-chrome-muted hover:text-chrome-text",
                )}
              >
                <Icon size={15} aria-hidden />
                {t(`steps.${step}`)}
                {badge[step] && (
                  <span className="num hidden rounded-sm border border-chrome-raised px-1 text-[11px] text-chrome-muted lg:inline">{badge[step]}</span>
                )}
              </a>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
