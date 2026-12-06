import { useTranslation } from "react-i18next";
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
    <nav aria-label={t("shell.steps_label")}>
      <ol className="flex items-center gap-1">
        {STEPS.map((step) => {
          const active = step === current;
          return (
            <li key={step}>
              <a
                href={`#/${step}`}
                data-tour={step}
                aria-current={active ? "page" : undefined}
                onClick={() => onChange(step)}
                className={cn(
                  "flex items-center gap-1.5 whitespace-nowrap rounded-sm px-1.5 py-1 text-sm lg:px-2 no-underline transition-colors",
                  active
                    ? "bg-accent-soft font-medium text-accent"
                    : "text-muted hover:bg-surface-muted hover:text-text",
                )}
              >
                {t(`steps.${step}`)}
                {badge[step] && (
                  <span className="num hidden rounded-sm bg-surface-muted px-1 text-[11px] text-muted lg:inline">{badge[step]}</span>
                )}
              </a>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
